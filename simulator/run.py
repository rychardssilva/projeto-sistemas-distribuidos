import argparse
import math
import random
import time
import uuid
from datetime import timedelta
import requests
from common.domain import timestamp, utcnow
from common.http import service_token

def scenario_capture(seed, site, at, interval):
    # Preserva as chaves do cenário padrão e separa cenários com cadências diferentes.
    scenario = 'bme280-v3' if interval == 10 else f'bme280-v3-interval-{float(interval).hex()}'
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f'{scenario}/{seed}/{site}/{at.isoformat()}'))

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--count', type=int, default=120)
    p.add_argument('--seed', type=int, default=42)
    p.add_argument('--interval', type=float, default=10)
    p.add_argument('--start', default='2026-11-14T15:00:00-03:00')
    p.add_argument('--realtime', action='store_true')
    p.add_argument('--site', default='estufa-01')
    args = p.parse_args()
    if args.count <= 0:
        p.error('--count deve ser maior que zero')
    if not math.isfinite(args.interval) or args.interval <= 0:
        p.error('--interval deve ser finito e maior que zero')
    import os
    base = os.getenv('MEASUREMENTS_URL', 'http://measurements:8000')
    rng, start = random.Random(args.seed), timestamp(args.start)
    pressure = 1013.25
    token = service_token('simulator', 'measurements:write')
    for n in range(args.count):
        site = args.site
        at = utcnow() if args.realtime else start+timedelta(seconds=n*args.interval)
        capture = scenario_capture(args.seed, site, at, args.interval)
        pressure = min(1030, max(990, pressure+rng.uniform(-0.05, 0.05)))
        body = {'site_id': site, 'sensor_id': 'bme280-simulado-01', 'captured_at': at.isoformat(), 'capture_id': capture, 'source': 'simulated' if args.realtime else 'simulated_scenario', 'temperature_c': round(rng.uniform(20, 30), 2), 'humidity_pct': round(rng.uniform(40, 80), 2), 'pressure_hpa': round(pressure, 2)}
        for attempt in range(3):
            try:
                response = requests.post(base+'/readings', json=body, headers={'Authorization': 'Bearer '+token, 'Idempotency-Key': capture}, timeout=10)
                if response.status_code == 401:
                    token = service_token('simulator', 'measurements:write')
                    continue
                response.raise_for_status()
                break
            except requests.RequestException:
                if attempt == 2: raise
                time.sleep(attempt+1)
        else: raise RuntimeError('Authentication failed repeatedly')
        print(f'{n+1}/{args.count}: {site} {at.isoformat()}', flush=True)
        if args.realtime: time.sleep(args.interval)

if __name__ == '__main__': main()
