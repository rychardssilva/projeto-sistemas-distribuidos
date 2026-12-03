"""Leituras no InfluxDB local; catálogo e confirmações técnicas em SQLite."""
import csv
import io
import json
import os
from pathlib import Path
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import requests
from common.domain import timestamp, utcnow
from common.http import APIError


@contextmanager
def control_db():
    connection = sqlite3.connect(os.getenv('MEASUREMENTS_DB', '/data/measurements.sqlite'), timeout=30)
    connection.row_factory = sqlite3.Row
    connection.execute('PRAGMA journal_mode=WAL')
    connection.execute('CREATE TABLE IF NOT EXISTS sites (site_id TEXT PRIMARY KEY, name TEXT NOT NULL, is_demo INTEGER NOT NULL DEFAULT 0)')
    connection.execute('CREATE TABLE IF NOT EXISTS ingestions (id TEXT PRIMARY KEY, measurement_id TEXT UNIQUE NOT NULL, payload_hash TEXT NOT NULL, status TEXT NOT NULL)')
    try:
        with connection: yield connection
    finally: connection.close()


class InfluxStore:
    def __init__(self):
        self.url = os.getenv('LOCAL_INFLUX_URL', 'http://influxdb:8086').rstrip('/')
        self.org = os.getenv('LOCAL_INFLUX_ORG', 'observatorio')
        self.bucket = os.getenv('LOCAL_INFLUX_BUCKET', 'leituras')
        self.token = os.getenv('LOCAL_INFLUX_TOKEN', '')

    def request(self, path, **kwargs):
        if not self.token: raise APIError(503, 'influx_not_configured', 'Execute a configuração do InfluxDB local')
        try:
            response = requests.post(self.url+path, headers={'Authorization': 'Token '+self.token}, timeout=(5, 45), allow_redirects=False, **kwargs)
            if response.status_code not in (200, 204):
                response.close()
                raise APIError(503, 'influx_unavailable', 'InfluxDB local indisponível; confira configuração e acesso')
            return response
        except requests.RequestException:
            raise APIError(503, 'influx_unavailable', 'Não foi possível acessar o InfluxDB local') from None

    def write(self, row):
        def tag(value):
            return str(value).replace('\\', '\\\\').replace(' ', '\\ ').replace(',', '\\,').replace('=', '\\=').replace('\n', '').replace('\r', '')
        meta = row.get('meta', row)
        tags = {'measurement_id': row['measurement_id'], 'site_id': meta['site_id'], 'sensor_id': meta['sensor_id'], 'source': row['source']}
        if row.get('capture_id'): tags['capture_id'] = row['capture_id']
        fields = [name+'='+str(float(row[name])) for name in ('temperature_c', 'humidity_pct', 'pressure_hpa') if row.get(name) is not None]
        if row.get('rssi') is not None: fields.append('rssi='+str(float(row['rssi'])))
        if row.get('received_at'): fields.append('received_at='+json.dumps(str(row['received_at'])))
        at = timestamp(row['captured_at']) if isinstance(row['captured_at'], str) else row['captured_at']
        epoch = datetime(1970, 1, 1, tzinfo=timezone.utc)
        delta = at-epoch
        microseconds = (delta.days*86400+delta.seconds)*1000000+delta.microseconds
        line = 'readings,'+','.join(key+'='+tag(value) for key,value in tags.items())+' '+','.join(fields)+' '+str(microseconds)
        self.request('/api/v2/write', params={'org': self.org, 'bucket': self.bucket, 'precision': 'us'}, data=line.encode()).close()

    def upsert_collected(self, row):
        """Preserva o primeiro recebimento e reconcilia mudanças de local sem duplicar o ponto."""
        identifier = row['capture_id']
        previous = self.readings(measurement_id=identifier)
        meta = {'site_id': row['site_id'], 'sensor_id': row['sensor_id']}
        def same_point(old):
            return old['meta']==meta and old['source']==row['source'] and old.get('capture_id')==identifier and timestamp(old['captured_at'])==timestamp(row['captured_at'])
        current = next((old for old in previous if same_point(old)), None)
        received = [old['received_at'] for old in previous if old.get('received_at')]
        first_received = min(received, key=timestamp) if received else utcnow().isoformat()
        fields = [field for field in ('temperature_c','humidity_pct','pressure_hpa','rssi') if field in row]
        changed = current is None or any(current.get(field)!=row[field] for field in fields)
        if changed:
            # Confirma a nova escrita antes de remover a localização antiga.
            self.write({**row, 'measurement_id': identifier, 'received_at': first_received})
        obsolete = [old for old in previous if not same_point(old)]
        for old in obsolete:
            tags = {'measurement_id': identifier, 'site_id': old['meta']['site_id'], 'sensor_id': old['meta']['sensor_id'], 'source': old['source']}
            if old.get('capture_id'): tags['capture_id'] = old['capture_id']
            predicate = '_measurement="readings" AND '+' AND '.join(key+'='+json.dumps(value,ensure_ascii=False) for key,value in tags.items())
            at = timestamp(old['captured_at'])
            self.request('/api/v2/delete', params={'org':self.org,'bucket':self.bucket}, json={'start':at.isoformat(),'stop':(at+timedelta(microseconds=1)).isoformat(),'predicate':predicate}).close()
        return changed or bool(obsolete)

    def readings(self, start=None, end=None, site=None, measurement_id=None, maximum=50000, respect_view=True):
        quote = json.dumps
        begin = timestamp(start).isoformat() if start else '1970-01-01T00:00:00Z'
        stop = (timestamp(end)+timedelta(microseconds=1)).isoformat() if end else '2200-01-01T00:00:00Z'
        query = f'from(bucket: {quote(self.bucket)}) |> range(start: time(v: {quote(begin)}), stop: time(v: {quote(stop)})) |> filter(fn: (r) => r._measurement == "readings")'
        config_path=Path(os.getenv('INFLUX_CONFIG','/config/influx.json'))
        try:
            settings=json.loads(config_path.read_text(encoding='utf-8')) if config_path.is_file() else {}
            if not isinstance(settings,dict): raise ValueError('Objeto obrigatório')
            view=settings.get('view','all')
        except (OSError,ValueError,TypeError):
            raise APIError(503,'invalid_view','Configuração de medições indisponível; confira influx.json') from None
        if view not in ('all','real','simulated'): raise APIError(503,'invalid_view','Configure view como all, real ou simulated')
        if not respect_view:view='all'
        # A consulta por ID também é usada para idempotência e não deve ocultar registros existentes.
        if not measurement_id and view=='real': query+=' |> filter(fn: (r) => r.source == "influxdb" or r.source == "sensor_http" or r.source == "sensor_mqtt")'
        if not measurement_id and view=='simulated': query+=' |> filter(fn: (r) => r.source == "simulated" or r.source == "simulated_scenario")'
        if site: query += ' |> filter(fn: (r) => r.site_id == '+quote(site)+')'
        if measurement_id: query += ' |> filter(fn: (r) => r.measurement_id == '+quote(measurement_id)+')'
        query += ' |> pivot(rowKey: ["_time"], columnKey: ["_field"], valueColumn: "_value") |> group() |> limit(n: '+str(maximum+1)+')'
        response = self.request('/api/v2/query', params={'org': self.org}, json={'query': query, 'type': 'flux'})
        try:
            header, rows = None, []
            for values in csv.reader(io.StringIO(response.text)):
                if not values or not any(values) or values[0].startswith('#'): continue
                if '_time' in values: header = values; continue
                if header is None or len(values) != len(header): raise APIError(503, 'influx_response', 'Resposta inválida do InfluxDB local')
                record = dict(zip(header, values))
                row = {'measurement_id': record['measurement_id'], 'capture_id': record.get('capture_id') or None, 'captured_at': record['_time'], 'received_at': record.get('received_at'), 'meta': {'site_id': record['site_id'], 'sensor_id': record['sensor_id']}, 'source': record['source']}
                for field in ('temperature_c', 'humidity_pct', 'pressure_hpa', 'rssi'):
                    if record.get(field): row[field] = float(record[field])
                rows.append(row)
                if len(rows) > maximum: raise APIError(413, 'period_too_large', 'Reduza o período para até 50 mil leituras')
            return sorted(rows, key=lambda row: (-timestamp(row['captured_at']).timestamp(), row['measurement_id']))
        except (KeyError,ValueError,TypeError,csv.Error):
            raise APIError(503,'influx_response','Resposta inválida do InfluxDB local') from None
        finally: response.close()

    def clear(self, simulated_only=True, demo_sensors=None):
        # As origens simuladas são apagadas separadamente para preservar dados reais.
        predicates = ['_measurement="readings" AND source="'+source+'"' for source in ('simulated', 'simulated_scenario')] if simulated_only else ['_measurement="readings"']
        if demo_sensors is not None:
            if not simulated_only:raise ValueError('A limpeza demo preserva dados reais')
            if any(not isinstance(sensor,str) or not sensor.startswith('bme280-demo-') for sensor in demo_sensors):raise ValueError('Sensor de demonstração inválido')
            predicates=['_measurement="readings" AND source="simulated" AND sensor_id='+json.dumps(sensor) for sensor in sorted(set(demo_sensors))]
        for predicate in predicates:
            self.request('/api/v2/delete', params={'org': self.org, 'bucket': self.bucket}, json={'start': '1970-01-01T00:00:00Z', 'stop': '2200-01-01T00:00:00Z', 'predicate': predicate}).close()
