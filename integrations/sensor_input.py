"""Entrada de leituras reais por JSON; horários e unidades são explícitos."""
import hmac
import json
import os
from datetime import datetime, timezone
from pathlib import Path
import uuid
from flask import request
from common.domain import finite, timestamp
from common.http import APIError, app_base
from common.sites import normalize_site_id
from services.measurements.store import InfluxStore, control_db


DEFAULT_CONFIG = {
    'enabled': False, 'mode': 'http', 'origin': 'sensor-apresentacao',
    'fields': {'temperature_c': 'temperature', 'humidity_pct': 'humidity', 'pressure_hpa': 'pressure'},
    'pressure_unit': 'Pa', 'timestamp_field': 'timestamp', 'timestamp_unit': 'iso',
    'site_field': 'site_id', 'sensor_field': 'sensor_id', 'rssi_field': 'rssi',
    'default_site': 'demonstracao', 'default_sensor': 'sensor-demonstracao', 'site_map': {},
    'mqtt': {'host': '', 'port': 8883, 'topic': 'sensores/leituras', 'tls': True, 'username': '', 'client_id': 'observatorio-sensor'},
}


def settings():
    path = Path(os.getenv('SENSOR_CONFIG', '/config/sensor.json'))
    return json.loads(path.read_text(encoding='utf-8')) if path.is_file() else dict(DEFAULT_CONFIG)


def normalize(body, config, transport):
    if not isinstance(body, dict): raise ValueError('Cada leitura deve ser um objeto JSON')
    if transport not in ('http', 'mqtt'): raise ValueError('Transporte inválido')
    unit = config.get('timestamp_unit', 'iso')
    value = body[config.get('timestamp_field', 'timestamp')]
    if unit == 'iso': at = timestamp(value)
    elif unit in ('s', 'ms'):
        finite(value)
        try: at = datetime.fromtimestamp(value / (1000 if unit == 'ms' else 1), timezone.utc)
        except (OverflowError, OSError): raise ValueError('Horário inválido') from None
    else: raise ValueError('Unidade de horário inválida')
    if not 1970 <= at.year < 2200: raise ValueError('Horário fora do intervalo suportado')
    site = body.get(config.get('site_field', 'site_id'))
    if site is None or site == '': site = config.get('default_site', 'demonstracao')
    else: site = config.get('site_map', {}).get(str(site), site)
    site = normalize_site_id(site)
    sensor = body.get(config.get('sensor_field', 'sensor_id'))
    if sensor is None or sensor == '': sensor = config.get('default_sensor', 'sensor-demonstracao')
    if not isinstance(sensor, str) or not 1 <= len(sensor) <= 100 or any(c in sensor for c in '\r\n'): raise ValueError('Identificação de sensor inválida')
    fields = config.get('fields', DEFAULT_CONFIG['fields'])
    if set(fields) != set(DEFAULT_CONFIG['fields']) or len(set(fields.values())) != 3: raise ValueError('Mapeamento de campos inválido')
    values = {key: finite(body[name]) for key, name in fields.items()}
    if config.get('pressure_unit') == 'Pa': values['pressure_hpa'] /= 100
    elif config.get('pressure_unit') != 'hPa': raise ValueError('Unidade de pressão inválida')
    finite(values['temperature_c'], -40, 85); finite(values['humidity_pct'], 0, 100); finite(values['pressure_hpa'], 300, 1100)
    rssi = body.get(config.get('rssi_field', 'rssi'))
    if rssi is not None: values['rssi'] = finite(rssi, -200, 0)
    origin = config.get('origin', 'sensor-apresentacao')
    if not isinstance(origin, str) or not 1 <= len(origin) <= 100: raise ValueError('Origem inválida')
    # A mesma origem, sensor e instante identificam um ponto, inclusive em reenvios.
    identity = json.dumps([origin, sensor, at.isoformat()], ensure_ascii=False)
    identifier = str(uuid.uuid5(uuid.NAMESPACE_URL, 'sensor-json/' + identity))
    return {**values, 'site_id': site, 'sensor_id': sensor, 'captured_at': at.isoformat(),
            'capture_id': identifier, 'source': 'sensor_' + transport}


def receive(body, config, transport, store=None):
    items = body if isinstance(body, list) else [body]
    if not 1 <= len(items) <= 100: raise ValueError('Envie de uma a cem leituras')
    rows = [normalize(item, config, transport) for item in items]
    # Valida todo o lote antes de escrever. Reenvios recuperam falhas parciais de armazenamento.
    store = store or InfluxStore()
    changed = 0
    for row in rows:
        with control_db() as db:
            db.execute('INSERT OR IGNORE INTO sites(site_id,name) VALUES (?,?)', (row['site_id'], row['site_id']))
        changed += bool(store.upsert_collected(row))
    return {'accepted': len(rows), 'changed': changed, 'measurement_ids': [row['capture_id'] for row in rows]}


def create_app():
    app = app_base('sensor-input')
    app.config['MAX_CONTENT_LENGTH'] = 256 * 1024

    @app.post('/readings')
    def readings():
        config = settings()
        if not config.get('enabled') or config.get('mode') != 'http': raise APIError(503, 'sensor_disabled', 'Entrada HTTP do sensor desativada')
        path = Path(os.getenv('SENSOR_TOKEN_FILE', '/config/sensor-token'))
        expected = path.read_text(encoding='utf-8').strip() if path.is_file() else ''
        supplied = request.headers.get('Authorization', '')
        if len(expected) < 32 or not hmac.compare_digest(supplied.encode(), ('Bearer ' + expected).encode()):
            raise APIError(401, 'sensor_credentials', 'Credencial técnica do sensor inválida')
        return receive(request.get_json(), config, 'http'), 200
    return app
