"""Consulta InfluxDB 2 com Flux e importa leituras pela API OAuth do projeto."""
import argparse
import csv
import io
import json
import os
import time
import uuid
from datetime import timedelta
from pathlib import Path
from urllib.parse import urlsplit

import requests
from common.domain import finite, timestamp, utcnow
from common.http import service_token
from common.sites import SITES

FIELDS = {'temperature_c', 'humidity_pct', 'pressure_hpa'}
MAX_RESPONSE_BYTES = 20*1024*1024


def validate_config(config):
    if not isinstance(config, dict):
        raise ValueError('Configuração InfluxDB deve ser um objeto JSON')
    for key in ('url', 'org', 'bucket', 'measurement'):
        if not isinstance(config.get(key), str) or not config[key].strip():
            raise ValueError(f'Configure {key} no arquivo InfluxDB')
    url = urlsplit(config['url'])
    if url.scheme not in ('http', 'https') or not url.hostname or url.username or url.password or url.query or url.fragment:
        raise ValueError('URL InfluxDB deve ser HTTP/HTTPS, sem credenciais ou parâmetros')
    fields = config.get('fields', {})
    if not isinstance(fields, dict) or set(fields) != FIELDS or any(not isinstance(value, str) or not value for value in fields.values()) or len(set(fields.values())) != 3:
        raise ValueError('Mapeie três campos distintos: temperature_c, humidity_pct e pressure_hpa')
    tags = config.get('tags', {})
    if not isinstance(tags, dict) or set(tags) != {'site', 'sensor'} or any(not isinstance(value, str) or not value for value in tags.values()):
        raise ValueError('Mapeie as tags site e sensor do InfluxDB')
    if len(set(tags.values())) != 2 or any(value.startswith('_') for value in tags.values()):
        raise ValueError('As tags de local e sensor devem ser distintas e não reservadas')
    mapping = config.get('site_map')
    if not isinstance(mapping, dict) or not mapping or any(not isinstance(key, str) or not key or not isinstance(value, str) or value not in SITES for key, value in mapping.items()):
        raise ValueError('Mapeie os locais externos para as estufas cadastradas')
    if config.get('pressure_unit') not in ('Pa', 'hPa'):
        raise ValueError('Informe explicitamente pressure_unit como Pa ou hPa')
    return config


def flux_query(config, start, stop):
    start, stop = timestamp(start), timestamp(stop)
    if start >= stop:
        raise ValueError('O início deve ser anterior ao fim da consulta')
    quoted = lambda value: json.dumps(value, ensure_ascii=False)
    fields = ' or '.join('r._field == '+quoted(value) for value in config['fields'].values())
    columns = ['_time', '_field', '_value', config['tags']['site'], config['tags']['sensor']]
    return (f'from(bucket: {quoted(config["bucket"])})\n'
            f'  |> range(start: time(v: {quoted(start.isoformat())}), stop: time(v: {quoted(stop.isoformat())}))\n'
            f'  |> filter(fn: (r) => r._measurement == {quoted(config["measurement"])})\n'
            f'  |> filter(fn: (r) => {fields})\n'
            f'  |> keep(columns: {quoted(columns)})')


def parse_readings(text, config, maximum=50000):
    validate_config(config)
    header, groups = None, {}
    site_tag, sensor_tag = config['tags']['site'], config['tags']['sensor']
    inverse_fields = {value: key for key, value in config['fields'].items()}
    for row in csv.reader(io.StringIO(text)):
        if not row or not any(row) or row[0].startswith('#'):
            continue
        if '_time' in row and '_field' in row and '_value' in row:
            header = row
            continue
        if header is None or row[:2] == ['error', 'reference'] or len(row) != len(header):
            raise ValueError('Resposta CSV incompatível; confira InfluxDB 2, consulta e mapeamento')
        record = dict(zip(header, row))
        if record.get('_field') not in inverse_fields:
            raise ValueError('A resposta contém um campo não solicitado')
        at, site, sensor = record.get('_time', ''), record.get(site_tag, ''), record.get(sensor_tag, '')
        timestamp(at)
        if site not in config['site_map']:
            raise ValueError('Local externo sem mapeamento; ajuste site_map antes de importar')
        if not sensor or len(sensor) > 100:
            raise ValueError('Identificação do sensor ausente ou maior que 100 caracteres')
        values = groups.setdefault((at, site, sensor), {})
        if len(groups) > maximum:
            raise ValueError('Consulta excedeu o limite de leituras; reduza o período')
        field = inverse_fields[record['_field']]
        try:
            value = float(record['_value'])
        except (ValueError, TypeError):
            raise ValueError('Um dos campos ambientais não contém um número') from None
        if field == 'pressure_hpa' and config['pressure_unit'] == 'Pa':
            value /= 100
        finite(value)
        if field in values and values[field] != value:
            raise ValueError('Mais de um valor para o mesmo instante, local, sensor e campo')
        values[field] = value
    readings = []
    for (at, site, sensor), values in sorted(groups.items()):
        if set(values) != FIELDS:
            raise ValueError('Leitura incompleta: temperatura, umidade e pressão devem compartilhar o instante e as tags')
        finite(values['temperature_c'], -40, 85)
        finite(values['humidity_pct'], 0, 100)
        finite(values['pressure_hpa'], 300, 1100)
        identity = json.dumps([config['url'].rstrip('/'), config['org'], config['bucket'], config['measurement'], at, site, sensor], ensure_ascii=False)
        capture = str(uuid.uuid5(uuid.NAMESPACE_URL, 'influxdb-v2/'+identity))
        readings.append({'site_id': config['site_map'][site], 'sensor_id': sensor, 'captured_at': at, 'capture_id': capture, 'source': 'influxdb', **values})
    return readings


def query_readings(config, start, stop, token, maximum=50000):
    validate_config(config)
    if not token:
        raise ValueError('Configure INFLUX_TOKEN com um token de leitura do banco externo')
    response = requests.post(config['url'].rstrip('/')+'/api/v2/query', params={'org': config['org']}, headers={'Authorization': 'Token '+token, 'Accept': 'application/csv', 'Content-Type': 'application/vnd.flux'}, data=flux_query(config, start, stop).encode('utf-8'), timeout=(5, 60), stream=True, allow_redirects=False)
    try:
        if response.status_code != 200:
            raise ValueError(f'Consulta InfluxDB recusada (HTTP {response.status_code}); confira acesso e configuração')
        data = bytearray()
        for chunk in response.iter_content(64*1024):
            data.extend(chunk)
            if len(data) > MAX_RESPONSE_BYTES:
                raise ValueError('Resposta InfluxDB muito grande; reduza o período')
        return parse_readings(data.decode('utf-8-sig'), config, maximum)
    finally:
        response.close()


def import_readings(readings):
    if not readings:
        return {'created': 0, 'existing': 0}
    token = service_token('collector', 'measurements:write')
    url = os.getenv('MEASUREMENTS_URL', 'http://measurements:8000').rstrip('/')+'/readings'
    counts = {'created': 0, 'existing': 0}
    for reading in readings:
        for attempt in range(3):
            try:
                response = requests.post(url, json=reading, headers={'Authorization': 'Bearer '+token, 'Idempotency-Key': 'influx-'+reading['capture_id']}, timeout=15)
                if response.status_code == 401:
                    token = service_token('collector', 'measurements:write')
                    continue
                if response.status_code == 409:
                    raise ValueError('Um ponto externo já importado mudou; as leituras locais são imutáveis')
                if response.status_code in (200, 201):
                    counts['created' if response.status_code == 201 else 'existing'] += 1
                    break
                response.raise_for_status()
                raise ValueError('A API de medições retornou uma resposta inesperada')
            except requests.RequestException:
                if attempt == 2:
                    raise
                time.sleep(attempt+1)
        else:
            raise ValueError('Não foi possível autenticar a importação')
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', default='/config/influx.json')
    parser.add_argument('--start', help='Data inicial ISO com fuso; padrão: últimas 24 horas')
    parser.add_argument('--stop', help='Data final ISO com fuso; padrão: agora')
    parser.add_argument('--max-records', type=int, default=50000)
    parser.add_argument('--dry-run', action='store_true', help='Consulta e valida sem gravar no MongoDB')
    args = parser.parse_args()
    try:
        if not 1 <= args.max_records <= 50000:
            raise ValueError('--max-records deve estar entre 1 e 50000')
        now = utcnow()
        config = json.loads(Path(args.config).read_text(encoding='utf-8'))
        rows = query_readings(config, args.start or (now-timedelta(days=1)).isoformat(), args.stop or now.isoformat(), os.getenv('INFLUX_TOKEN', ''), args.max_records)
        summary = {'source': 'influxdb', 'readings': len(rows), 'dry_run': args.dry_run}
        if not args.dry_run:
            summary.update(import_readings(rows))
        print(json.dumps(summary, ensure_ascii=False))
    except (OSError, ValueError, requests.RequestException) as exc:
        message = 'Falha de comunicação; confira endereço, rede e credenciais locais' if isinstance(exc, requests.RequestException) else str(exc)
        parser.exit(1, message+'\n')


if __name__ == '__main__':
    main()
