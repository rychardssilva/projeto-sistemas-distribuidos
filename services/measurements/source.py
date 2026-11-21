"""Consulta a fonte selecionada sem copiar leituras externas para o MongoDB."""
import json
import os
from datetime import timedelta
from pathlib import Path

import requests
from common.domain import timestamp, utcnow
from common.http import APIError
from integrations.influxdb import query_readings


def source_mode():
    mode = os.getenv('MEASUREMENTS_SOURCE', 'simulated')
    if mode not in ('simulated', 'influxdb'):
        raise APIError(503, 'source_not_configured', 'Fonte de medições inválida')
    return mode


def external_readings(start=None, end=None, site=None):
    try:
        stop = timestamp(end) if end else utcnow()
        begin = timestamp(start) if start else stop-timedelta(days=1)
        if begin > stop:
            raise ValueError('Período inválido')
        config = json.loads(Path(os.getenv('INFLUX_CONFIG', '/config/influx.json')).read_text(encoding='utf-8'))
        # range() do Flux exclui o fim; a API do projeto inclui o instante final.
        rows = query_readings(config, begin.isoformat(), (stop+timedelta(microseconds=1)).isoformat(), os.getenv('INFLUX_TOKEN', ''))
        result = []
        for row in rows:
            at = timestamp(row['captured_at'])
            if begin <= at <= stop and (not site or row['site_id'] == site):
                result.append({**row, 'measurement_id': row['capture_id'], 'meta': {'site_id': row['site_id'], 'sensor_id': row['sensor_id']}})
        return sorted(result, key=lambda row: (-timestamp(row['captured_at']).timestamp(), row['measurement_id']))
    except (OSError, ValueError, OverflowError, requests.RequestException):
        raise APIError(503, 'influx_unavailable', 'Consulta ao InfluxDB indisponível; confira configuração, acesso ou reduza o período') from None
