import hashlib
import json
import os
import re
import threading
import uuid
from datetime import timedelta
from flask import g, request
from pymongo.errors import CollectionInvalid
from common.domain import correlate, finite, timestamp, utcnow
from common.http import APIError, app_base, clean, database, page, protect
from common.sites import SITES
from common.dashboard import overview
from services.measurements.source import source_mode, external_readings

def location_filter(site):
    # Registros anteriores à mudança de tema guardam a localização em meta.vase_id.
    return {'$or': [{'meta.site_id': site}, {'meta.site_id': {'$exists': False}, 'meta.vase_id': site}]}

def create_app():
    app = app_base('measurements')
    db = database('measurements')
    # Um único processo Gunicorn; a ingestão serializada contorna a limitação de índice único nas séries temporais.
    lock = threading.Lock()
    def seed():
        try: db.create_collection('readings', timeseries={'timeField': 'captured_at', 'metaField': 'meta', 'granularity': 'seconds'})
        except CollectionInvalid: pass
        db.readings.create_index([('meta.site_id', 1), ('captured_at', 1)])
        db.readings.create_index('measurement_id')
        for site_id, name in SITES.items():
            db.sites.update_one({'_id': site_id}, {'$setOnInsert': {'name': name, 'site_id': site_id, 'is_demo': True, 'sensor_model': 'BME280', 'created_at': utcnow()}}, upsert=True)
    @app.cli.command('seed')
    def seed_command(): seed()
    @app.get('/health/ready')
    def ready():
        db.command('ping')
        return {'status': 'ready'}
    @app.get('/sites')
    @protect('measurements', 'measurements:read')
    def sites(): return {'items': [clean(v) for v in db.sites.find().sort('site_id', 1)]}
    @app.get('/sites/<site_id>')
    @protect('measurements', 'measurements:read')
    def site(site_id): return clean(db.sites.find_one({'_id': site_id}))
    @app.post('/sites')
    @protect('measurements', 'measurements:write')
    def save_site():
        if g.identity.get('principal_type') != 'user': raise APIError(403, 'operator_required', 'Somente operadores cadastram locais')
        body = request.get_json()
        if not isinstance(body, dict): raise ValueError('Objeto JSON obrigatório')
        identifier, name = body.get('site_id', ''), body.get('name', '')
        if not isinstance(identifier, str) or not re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,63}', identifier): raise ValueError('Identificador: até 64 letras minúsculas, números, hífen ou sublinhado')
        if not isinstance(name, str) or not 1 <= len(name.strip()) <= 100: raise ValueError('Informe um nome de até 100 caracteres')
        db.sites.update_one({'_id': identifier}, {'$set': {'name': name.strip()}, '$setOnInsert': {'site_id': identifier, 'created_at': utcnow(), 'is_demo': False}}, upsert=True)
        return clean(db.sites.find_one({'_id': identifier})), 200
    @app.post('/readings')
    @protect('measurements', 'measurements:write')
    def ingest():
        if source_mode() == 'influxdb': raise APIError(403, 'read_only_source', 'Dados reais são consultados somente no InfluxDB')
        body = request.get_json()
        if not isinstance(body, dict): raise ValueError('Objeto JSON obrigatório')
        key = request.headers.get('Idempotency-Key', '')
        if not key or len(key) > 128: raise ValueError('Idempotency-Key obrigatório')
        if set(body) - {'site_id', 'sensor_id', 'temperature_c', 'humidity_pct', 'pressure_hpa', 'captured_at', 'capture_id', 'source'}: raise ValueError('Campos desconhecidos')
        if not isinstance(body.get('site_id'), str) or not db.sites.find_one({'_id': body['site_id']}): raise ValueError('Local monitorado inválido')
        if body.get('source') not in ('simulated', 'simulated_scenario'): raise ValueError('Origem inválida')
        if not isinstance(body.get('sensor_id'), str) or not 1 <= len(body['sensor_id']) <= 100: raise ValueError('Sensor inválido')
        captured = timestamp(body['captured_at'])
        finite(body['temperature_c'], -40, 85)
        finite(body['humidity_pct'], 0, 100)
        finite(body['pressure_hpa'], 300, 1100)
        if body.get('capture_id') is not None and (not isinstance(body['capture_id'], str) or len(body['capture_id']) > 128): raise ValueError('capture_id inválido')
        payload_hash = hashlib.sha256(json.dumps(body, sort_keys=True, allow_nan=False).encode()).hexdigest()
        ingestion_id = hashlib.sha256((g.identity['client_id']+'\0'+key).encode()).hexdigest()
        with lock:
            control = db.ingestions.find_one({'_id': ingestion_id})
            if control and control['payload_hash'] != payload_hash: raise APIError(409, 'idempotency_conflict', 'Chave já utilizada com outros dados')
            if not control:
                control = {'_id': ingestion_id, 'measurement_id': str(uuid.uuid4()), 'payload_hash': payload_hash, 'status': 'pending'}
                db.ingestions.insert_one(control)
            existing = db.readings.find_one({'measurement_id': control['measurement_id']})
            if not existing:
                existing = {'measurement_id': control['measurement_id'], 'capture_id': body.get('capture_id'), 'captured_at': captured, 'received_at': utcnow(), 'meta': {'site_id': body['site_id'], 'sensor_id': body['sensor_id']}, 'temperature_c': body['temperature_c'], 'humidity_pct': body['humidity_pct'], 'pressure_hpa': body['pressure_hpa'], 'source': body['source']}
                db.readings.insert_one(existing)
            db.ingestions.update_one({'_id': ingestion_id}, {'$set': {'status': 'confirmed'}})
        return clean(existing), 200 if control.get('status') == 'confirmed' else 201
    @app.get('/readings')
    @protect('measurements', 'measurements:read')
    def readings():
        limit, offset = page()
        if source_mode() == 'influxdb':
            for name in ('from', 'to'):
                if request.args.get(name): timestamp(request.args[name])
            if request.args.get('from') and request.args.get('to') and timestamp(request.args['from']) > timestamp(request.args['to']): raise ValueError('Período inválido')
            rows = external_readings(request.args.get('from'), request.args.get('to'), request.args.get('site_id'))
            return {'items': rows[offset:offset+limit], 'total': len(rows), 'offset': offset, 'limit': limit, 'source': 'influxdb'}
        query = {}
        if request.args.get('site_id'): query.update(location_filter(request.args['site_id']))
        times = {}
        for arg, op in [('from', '$gte'), ('to', '$lte')]:
            if request.args.get(arg): times[op] = timestamp(request.args[arg])
        if '$gte' in times and '$lte' in times and times['$gte'] > times['$lte']: raise ValueError('Período inválido')
        if times: query['captured_at'] = times
        return {'items': [clean(r) for r in db.readings.find(query).sort([('captured_at', -1), ('measurement_id', 1)]).skip(offset).limit(limit)], 'total': db.readings.count_documents(query), 'offset': offset, 'limit': limit}
    @app.get('/overview')
    @protect('measurements', 'measurements:read')
    def dashboard_overview():
        bounds = {}
        for name, op in [('from', '$gte'), ('to', '$lte')]:
            if request.args.get(name): bounds[op] = timestamp(request.args[name])
        if '$gte' in bounds and '$lte' in bounds and bounds['$gte'] > bounds['$lte']: raise ValueError('Período inválido')
        if source_mode() == 'influxdb':
            rows = external_readings(request.args.get('from'), request.args.get('to'), request.args.get('site_id'))
        else:
            query = location_filter(request.args['site_id']) if request.args.get('site_id') else {}
            if bounds: query['captured_at'] = bounds
            rows = [clean(row) for row in db.readings.find(query).limit(50001)]
            if len(rows) > 50000: raise APIError(413, 'period_too_large', 'Reduza o período para até 50 mil leituras')
        return {**overview(rows), 'source': source_mode()}
    @app.post('/associations')
    @protect('measurements', 'measurements:read')
    def associations():
        body = request.get_json()
        if not isinstance(body, dict): raise ValueError('Objeto JSON obrigatório')
        items = body.get('items')
        if not isinstance(items, list) or not 1 <= len(items) <= 12: raise ValueError('Informe de uma a doze fotografias')
        for item in items:
            if not isinstance(item, dict) or not all(isinstance(item.get(k), str) and item[k] for k in ('image_id', 'site_id', 'captured_at')): raise ValueError('Fotografia inválida')
            if item.get('capture_id') is not None and (not isinstance(item['capture_id'], str) or len(item['capture_id']) > 128): raise ValueError('Identificador de captura inválido')
        window = float(os.getenv('MATCH_WINDOW_SECONDS', '600'))
        finite(window, 0, 600)
        instants = [timestamp(item['captured_at']) for item in items]
        try: start, end = min(instants)-timedelta(seconds=window), max(instants)+timedelta(seconds=window)
        except OverflowError: raise ValueError('Período fora do intervalo suportado') from None
        if source_mode() == 'influxdb': rows = external_readings(start.isoformat(), end.isoformat())
        else:
            rows = [clean(row) for row in db.readings.find({'captured_at': {'$gte': start, '$lte': end}}).limit(50001)]
            if len(rows) > 50000: raise APIError(413, 'period_too_large', 'Reduza o período')
        return {'items': {item['image_id']: correlate(rows, item['site_id'], at, item.get('capture_id'), window) for item, at in zip(items, instants)}}
    @app.get('/readings/<measurement_id>')
    @protect('measurements', 'measurements:read')
    def reading(measurement_id):
        if source_mode() == 'influxdb': raise APIError(400, 'period_required', 'Consulte leituras externas por período')
        return clean(db.readings.find_one({'measurement_id': measurement_id}))
    @app.get('/nearest')
    @protect('measurements', 'measurements:read')
    def nearest():
        at = timestamp(request.args['captured_at'])
        site = request.args['site_id']
        capture = request.args.get('capture_id')
        window = float(request.args.get('window', os.getenv('MATCH_WINDOW_SECONDS', '600')))
        finite(window, 0, 600)
        try:
            start, end = at-timedelta(seconds=window), at+timedelta(seconds=window)
        except OverflowError:
            raise ValueError('Data fora do intervalo suportado para associação')
        if source_mode() == 'influxdb':
            return correlate(external_readings(start.isoformat(), end.isoformat(), site), site, at, None, window)
        query = {**location_filter(site), 'captured_at': {'$gte': start, '$lte': end}}
        matches = list(db.readings.find({**query, 'capture_id': capture})) if capture else []
        matches = matches or list(db.readings.find(query))
        return correlate([clean(r) for r in matches], site, at, capture, window)
    return app
