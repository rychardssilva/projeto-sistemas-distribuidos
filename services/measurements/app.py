import hashlib
import json
import os
import threading
import uuid
from datetime import timedelta
from flask import g, request
from pymongo.errors import CollectionInvalid
from common.domain import correlate, finite, timestamp, utcnow
from common.http import APIError, app_base, clean, database, page, protect

def create_app():
    app = app_base('measurements')
    db = database('measurements')
    # Um único processo Gunicorn; a ingestão serializada contorna a limitação de índice único nas séries temporais.
    lock = threading.Lock()
    def seed():
        try: db.create_collection('readings', timeseries={'timeField': 'captured_at', 'metaField': 'meta', 'granularity': 'seconds'})
        except CollectionInvalid: pass
        db.readings.create_index([('meta.vase_id', 1), ('captured_at', 1)])
        db.readings.create_index('measurement_id')
        for vase in ('01', '02'):
            db.vases.update_one({'_id': vase}, {'$setOnInsert': {'vase_id': vase, 'label': 'VASO '+vase, 'created_at': utcnow()}}, upsert=True)
    @app.cli.command('seed')
    def seed_command(): seed()
    @app.get('/health/ready')
    def ready():
        db.command('ping')
        return {'status': 'ready'}
    @app.get('/vases')
    @protect('measurements', 'measurements:read')
    def vases(): return {'items': [clean(v) for v in db.vases.find().sort('vase_id', 1)]}
    @app.post('/readings')
    @protect('measurements', 'measurements:write')
    def ingest():
        body = request.get_json()
        if not isinstance(body, dict): raise ValueError('Objeto JSON obrigatório')
        key = request.headers.get('Idempotency-Key', '')
        if not key or len(key) > 128: raise ValueError('Idempotency-Key obrigatório')
        if set(body) - {'vase_id', 'sensor_id', 'temperature_c', 'humidity_pct', 'captured_at', 'capture_id', 'source'}: raise ValueError('Campos desconhecidos')
        if not isinstance(body.get('vase_id'), str) or not db.vases.find_one({'_id': body['vase_id']}): raise ValueError('Vaso inválido')
        if body.get('source') not in ('simulated', 'simulated_scenario'): raise ValueError('Origem inválida')
        if not isinstance(body.get('sensor_id'), str) or not 1 <= len(body['sensor_id']) <= 100: raise ValueError('Sensor inválido')
        captured = timestamp(body['captured_at'])
        finite(body['temperature_c'], -50, 100)
        finite(body['humidity_pct'], 0, 100)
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
                existing = {'measurement_id': control['measurement_id'], 'capture_id': body.get('capture_id'), 'captured_at': captured, 'received_at': utcnow(), 'meta': {'vase_id': body['vase_id'], 'sensor_id': body['sensor_id']}, 'temperature_c': body['temperature_c'], 'humidity_pct': body['humidity_pct'], 'source': body['source']}
                db.readings.insert_one(existing)
            db.ingestions.update_one({'_id': ingestion_id}, {'$set': {'status': 'confirmed'}})
        return clean(existing), 200 if control.get('status') == 'confirmed' else 201
    @app.get('/readings')
    @protect('measurements', 'measurements:read')
    def readings():
        limit, offset = page()
        query = {}
        if request.args.get('vase_id'): query['meta.vase_id'] = request.args['vase_id']
        times = {}
        for arg, op in [('from', '$gte'), ('to', '$lte')]:
            if request.args.get(arg): times[op] = timestamp(request.args[arg])
        if times: query['captured_at'] = times
        return {'items': [clean(r) for r in db.readings.find(query).sort([('captured_at', -1), ('measurement_id', 1)]).skip(offset).limit(limit)], 'total': db.readings.count_documents(query), 'offset': offset, 'limit': limit}
    @app.get('/readings/<measurement_id>')
    @protect('measurements', 'measurements:read')
    def reading(measurement_id): return clean(db.readings.find_one({'measurement_id': measurement_id}))
    @app.get('/nearest')
    @protect('measurements', 'measurements:read')
    def nearest():
        at = timestamp(request.args['captured_at'])
        vase = request.args['vase_id']
        capture = request.args.get('capture_id')
        window = float(request.args.get('window', os.getenv('MATCH_WINDOW_SECONDS', '5')))
        finite(window, 0, 60)
        try:
            start, end = at-timedelta(seconds=window), at+timedelta(seconds=window)
        except OverflowError:
            raise ValueError('Data fora do intervalo suportado para associação')
        query = {'meta.vase_id': vase, 'captured_at': {'$gte': start, '$lte': end}}
        matches = list(db.readings.find({'meta.vase_id': vase, 'capture_id': capture})) if capture else []
        matches = matches or list(db.readings.find(query))
        return correlate([clean(r) for r in matches], vase, at, capture, window)
    return app
