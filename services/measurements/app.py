import hashlib
import json
import os
import uuid
from datetime import timedelta
from flask import g, request
from common.domain import correlate, finite, timestamp, utcnow
from common.http import APIError, app_base, page, protect
from common.sites import SITES, normalize_site_id
from common.dashboard import overview
from services.measurements.store import InfluxStore, control_db


def create_app():
    app = app_base('measurements')
    store = InfluxStore()
    from services.measurements.alerts import register
    register(app)
    def seed():
        with control_db() as db:
            for site_id, name in SITES.items(): db.execute('INSERT OR IGNORE INTO sites VALUES (?,?,1)', (site_id, name))
            identifier = normalize_site_id(os.getenv('INFLUX_DEFAULT_SITE', 'demonstracao'))
            db.execute('INSERT OR IGNORE INTO sites VALUES (?,?,0)', (identifier, 'Local da demonstração'))
    @app.cli.command('seed')
    def seed_command(): seed()
    @app.get('/health/ready')
    def ready():
        with control_db() as db: db.execute('SELECT 1')
        store.readings(measurement_id='health-check', maximum=1)
        return {'status': 'ready'}
    @app.get('/sites')
    @protect('measurements', 'measurements:read')
    def sites():
        with control_db() as db: return {'items': [dict(row) for row in db.execute('SELECT * FROM sites ORDER BY site_id')]}
    @app.get('/sites/<site_id>')
    @protect('measurements', 'measurements:read')
    def site(site_id):
        with control_db() as db: found = db.execute('SELECT * FROM sites WHERE site_id=?', (site_id,)).fetchone()
        if not found: raise APIError(404, 'site_not_found', 'Local não encontrado')
        return dict(found)
    @app.post('/sites')
    @protect('measurements', 'measurements:write')
    def save_site():
        if g.identity.get('principal_type') != 'user': raise APIError(403, 'operator_required', 'Somente operadores cadastram locais')
        body = request.get_json()
        if not isinstance(body, dict): raise ValueError('Objeto JSON obrigatório')
        identifier, name = normalize_site_id(body.get('site_id', '')), body.get('name', '')
        if not isinstance(name, str) or not 1 <= len(name.strip()) <= 100: raise ValueError('Informe um nome de até 100 caracteres')
        with control_db() as db:
            db.execute('INSERT INTO sites(site_id,name) VALUES (?,?) ON CONFLICT(site_id) DO UPDATE SET name=excluded.name', (identifier, name.strip()))
        return {'site_id': identifier, 'name': name.strip()}
    @app.post('/readings')
    @protect('measurements', 'measurements:write')
    def ingest():
        body = request.get_json()
        if not isinstance(body, dict): raise ValueError('Objeto JSON obrigatório')
        key = request.headers.get('Idempotency-Key', '')
        if not key or len(key) > 128: raise ValueError('Idempotency-Key obrigatório')
        if set(body) - {'site_id', 'sensor_id', 'temperature_c', 'humidity_pct', 'pressure_hpa', 'captured_at', 'capture_id', 'source'}: raise ValueError('Campos desconhecidos')
        with control_db() as db:
            if not isinstance(body.get('site_id'), str) or not db.execute('SELECT 1 FROM sites WHERE site_id=?', (body['site_id'],)).fetchone(): raise ValueError('Local monitorado inválido')
        if body.get('source') not in ('simulated', 'simulated_scenario'): raise ValueError('Origem inválida')
        if not isinstance(body.get('sensor_id'), str) or not 1 <= len(body['sensor_id']) <= 100 or any(c in body['sensor_id'] for c in '\n\r'): raise ValueError('Sensor inválido')
        captured = timestamp(body['captured_at'])
        if not 1970 <= captured.year < 2200: raise ValueError('Data fora do intervalo suportado')
        finite(body['temperature_c'], -40, 85); finite(body['humidity_pct'], 0, 100); finite(body['pressure_hpa'], 300, 1100)
        if body.get('capture_id') is not None and (not isinstance(body['capture_id'], str) or len(body['capture_id']) > 128 or any(c in body['capture_id'] for c in '\n\r')): raise ValueError('capture_id inválido')
        payload_hash = hashlib.sha256(json.dumps(body, sort_keys=True, allow_nan=False).encode()).hexdigest()
        ingestion_id = hashlib.sha256((g.identity['client_id']+'\0'+key).encode()).hexdigest()
        # A identidade estável do ponto permite retomar uma escrita após queda sem duplicação.
        with control_db() as db:
            db.execute('BEGIN IMMEDIATE')
            old = db.execute('SELECT * FROM ingestions WHERE id=?', (ingestion_id,)).fetchone()
            if old and old['payload_hash'] != payload_hash: raise APIError(409, 'idempotency_conflict', 'Chave já utilizada com outros dados')
            mid = old['measurement_id'] if old else str(uuid.uuid5(uuid.NAMESPACE_URL, 'ingestion/'+ingestion_id))
            row = {key: body[key] for key in ('temperature_c','humidity_pct','pressure_hpa','source')}
            row.update(measurement_id=mid, capture_id=body.get('capture_id'), captured_at=captured.isoformat(), received_at=utcnow().isoformat(), meta={'site_id':body['site_id'],'sensor_id':body['sensor_id']})
            existing = store.readings(measurement_id=mid, maximum=1)
            if existing:
                # Também recupera uma escrita confirmada no InfluxDB antes da confirmação SQLite.
                previous = existing[0]
                if any(previous.get(k) != body.get(k) for k in ('temperature_c','humidity_pct','pressure_hpa','source','capture_id')) or previous['meta'] != row['meta'] or timestamp(previous['captured_at']) != captured:
                    raise APIError(409, 'idempotency_conflict', 'Chave já utilizada com outros dados')
            else: store.write(row)
            db.execute('INSERT INTO ingestions VALUES (?,?,?,?) ON CONFLICT(id) DO UPDATE SET status=excluded.status', (ingestion_id, mid, payload_hash, 'confirmed'))
        return (existing[0] if existing else row), 200 if old or existing else 201
    def query(start=None, end=None, site=None):
        for value in (start,end):
            if value and not 1970 <= timestamp(value).year < 2200: raise ValueError('Data fora do intervalo suportado')
        if start and end and timestamp(start)>timestamp(end): raise ValueError('Período inválido')
        return store.readings(start, end, site)
    @app.get('/readings')
    @protect('measurements', 'measurements:read')
    def readings():
        limit, offset = page()
        order=request.args.get('sort','newest')
        if order not in ('newest','oldest'):raise ValueError('Ordenação inválida')
        rows = query(request.args.get('from'), request.args.get('to'), request.args.get('site_id'))
        rows=sorted(rows,key=lambda row:((1 if order=='oldest' else -1)*timestamp(row['captured_at']).timestamp(),row['measurement_id']))
        return {'items': rows[offset:offset+limit], 'total': len(rows), 'offset': offset, 'limit': limit, 'source': 'local_influxdb', 'sort':order}
    @app.get('/overview')
    @protect('measurements', 'measurements:read')
    def dashboard_overview():
        return {**overview(query(request.args.get('from'), request.args.get('to'), request.args.get('site_id'))), 'source': 'local_influxdb'}
    @app.post('/associations')
    @protect('measurements', 'measurements:read')
    def associations():
        body = request.get_json()
        if not isinstance(body, dict): raise ValueError('Objeto JSON obrigatório')
        items = body.get('items')
        if not isinstance(items, list) or not 1 <= len(items) <= 12: raise ValueError('Informe de uma a doze fotografias')
        for item in items:
            if not isinstance(item, dict) or not all(isinstance(item.get(k), str) and item[k] for k in ('image_id', 'site_id', 'captured_at')): raise ValueError('Fotografia inválida')
            if item.get('capture_id') is not None and (not isinstance(item['capture_id'], str) or len(item['capture_id'])>128): raise ValueError('Identificador de captura inválido')
        window = float(os.getenv('MATCH_WINDOW_SECONDS', '600')); finite(window, 0, 600)
        instants = [timestamp(item['captured_at']) for item in items]
        if any(not 1970 <= at.year < 2200 for at in instants): raise ValueError('Data fora do intervalo suportado')
        start = max(timestamp('1970-01-01T00:00:00Z'), min(instants)-timedelta(seconds=window))
        end = min(timestamp('2199-12-31T23:59:59.999999Z'), max(instants)+timedelta(seconds=window))
        rows = query(start.isoformat(), end.isoformat())
        return {'items': {item['image_id']: correlate(rows, item['site_id'], at, item.get('capture_id'), window) for item,at in zip(items, instants)}}
    @app.get('/readings/<measurement_id>')
    @protect('measurements', 'measurements:read')
    def reading(measurement_id):
        rows = store.readings(measurement_id=measurement_id, maximum=1)
        if not rows: raise APIError(404, 'reading_not_found', 'Medição não encontrada')
        return rows[0]
    @app.get('/nearest')
    @protect('measurements', 'measurements:read')
    def nearest():
        at = timestamp(request.args['captured_at']); site = request.args['site_id']
        if not 1970 <= at.year < 2200: raise ValueError('Data fora do intervalo suportado')
        window = float(request.args.get('window', os.getenv('MATCH_WINDOW_SECONDS', '600'))); finite(window, 0, 600)
        start = max(timestamp('1970-01-01T00:00:00Z'), at-timedelta(seconds=window))
        end = min(timestamp('2199-12-31T23:59:59.999999Z'), at+timedelta(seconds=window))
        return correlate(query(start.isoformat(), end.isoformat(), site), site, at, request.args.get('capture_id'), window)
    return app
