"""Copia leituras da VPS para o InfluxDB local com retomada e sobreposição."""
import argparse
import hashlib
import json
import os
import time
from datetime import timedelta
from pathlib import Path
from common.domain import timestamp, utcnow
from integrations.influxdb import query_readings, validate_config
from services.measurements.store import InfluxStore, control_db


def atomic_json(path, value):
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(value, ensure_ascii=False), encoding='utf-8')
    temporary.replace(path)


def collect_once(store=None, now=None):
    config_path = Path(os.getenv('INFLUX_CONFIG', '/config/influx.json'))
    state_path = Path(os.getenv('COLLECTOR_STATE', '/data/collector.json'))
    status_path = state_path.with_name('collector-status.json')
    config = json.loads(config_path.read_text(encoding='utf-8'))
    if not config.get('enabled', False):
        atomic_json(status_path, {'state': 'aguardando configuração', 'checked_at': utcnow().isoformat()})
        return 0
    validate_config(config)
    token_file = Path(os.getenv('INFLUX_TOKEN_FILE', '/config/influx-token'))
    token = token_file.read_text(encoding='utf-8').strip() if token_file.is_file() else os.getenv('INFLUX_TOKEN', '')
    fingerprint = hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest()
    state = json.loads(state_path.read_text()) if state_path.exists() else {}
    now = now or utcnow()
    lookback = int(config.get('lookback_hours', 24))
    if not 1 <= lookback <= 720: raise ValueError('lookback_hours deve estar entre 1 e 720')
    start = timestamp(state['cursor'])-timedelta(hours=1) if state.get('config') == fingerprint else now-timedelta(hours=lookback)
    store = store or InfluxStore()
    total = 0
    progress_at = time.monotonic()
    def progress(cursor):
        atomic_json(status_path, {'state':'coletando','checked_at':utcnow().isoformat(),'readings_processed':total,'cursor':cursor.isoformat()})
    # Só avança o cursor depois de confirmar todas as escritas de cada intervalo.
    # A sobreposição recupera campos que chegaram separados e leituras atrasadas em até uma hora.
    while start < now:
        stop = min(start+timedelta(hours=1), now)
        progress(start)
        rows = query_readings({**config, 'allow_partial': True}, start.isoformat(), stop.isoformat(), token)
        for row in rows:
            with control_db() as db:
                db.execute('INSERT OR IGNORE INTO sites(site_id,name) VALUES (?,?)', (row['site_id'], 'Local da demonstração' if row['site_id']==config.get('default_site') else row['site_id']))
            store.upsert_collected(row)
            total += 1
            if time.monotonic()-progress_at >= 30:
                progress(start)
                progress_at = time.monotonic()
        atomic_json(state_path, {'config': fingerprint, 'cursor': stop.isoformat()})
        start = stop
    atomic_json(status_path, {'state': 'conectado', 'checked_at': utcnow().isoformat(), 'readings_processed': total, 'cursor': now.isoformat()})
    return total


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--once', action='store_true')
    args = parser.parse_args()
    while True:
        try:
            count = collect_once()
            print(json.dumps({'collector': 'ok', 'processed': count}), flush=True)
        except Exception as exc:
            # Erros de rede não devem expor URL privada, credenciais ou resposta do servidor.
            state = Path(os.getenv('COLLECTOR_STATE', '/data/collector.json'))
            atomic_json(state.with_name('collector-status.json'), {'state': 'falha na coleta; confira configuração e conexão', 'checked_at': utcnow().isoformat(), 'error_type': type(exc).__name__})
            print(json.dumps({'collector': 'error', 'error_type': type(exc).__name__}), flush=True)
            if args.once: raise SystemExit(1) from None
        if args.once: return
        time.sleep(30)


if __name__ == '__main__': main()
