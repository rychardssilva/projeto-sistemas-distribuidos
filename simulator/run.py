import argparse
import math
import random
import time
import uuid
from datetime import datetime, time as clock_time, timedelta
from zoneinfo import ZoneInfo
import requests
from common.domain import timestamp, utcnow
from common.http import service_token
from common.sites import SITES

# Rio de Janeiro usa a zona IANA America/Sao_Paulo; o nome técnico não é o local da coleta.
LOCAL_ZONE = ZoneInfo('America/Sao_Paulo')


def weekly_readings(count=10, seed=42, site=None, now=None):
    """Distribui um cenário sintético pela semana do Rio de Janeiro, de segunda a domingo."""
    today = (now or utcnow()).astimezone(LOCAL_ZONE).date()
    monday = today - timedelta(days=today.weekday())
    rng = random.Random(seed)
    days = (0, 0, 1, 2, 2, 3, 4, 4, 5, 6)
    hours = (6, 16, 9, 7, 18, 12, 6, 20, 10, 17)
    locations = list(SITES)
    for n in range(count):
        cycle, position = divmod(n, len(days))
        location = site or locations[n % len(locations)]
        at = datetime.combine(monday + timedelta(days=days[position]), clock_time(hours[position], rng.randrange(60), rng.randrange(60)), tzinfo=LOCAL_ZONE)
        # Segundos adicionais distinguem amostras extras sem mudar a semana.
        at += timedelta(seconds=cycle)
        temperature = round(25 + 7*math.cos((at.hour-15)*math.pi/12) + rng.uniform(-1.5, 1.5), 2)
        humidity = round(max(35, min(90, 112-2*temperature+rng.uniform(-8, 8))), 2)
        pressure = round(rng.uniform(995, 1025), 2)
        capture = str(uuid.uuid5(uuid.NAMESPACE_URL, f'bme280-week-v1/{seed}/{location}/{at.isoformat()}'))
        yield {'site_id': location, 'sensor_id': 'bme280-simulado-'+location, 'captured_at': at.isoformat(), 'capture_id': capture, 'source': 'simulated_scenario', 'temperature_c': temperature, 'humidity_pct': humidity, 'pressure_hpa': pressure}

def scenario_capture(seed, site, at, interval):
    # Preserva as chaves do cenário padrão e separa cenários com cadências diferentes.
    scenario = 'bme280-v3' if interval == 10 else f'bme280-v3-interval-{float(interval).hex()}'
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f'{scenario}/{seed}/{site}/{at.isoformat()}'))

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--count', type=int, default=10)
    p.add_argument('--seed', type=int, default=42)
    p.add_argument('--interval', type=float, default=10)
    p.add_argument('--start', help='Início com fuso para um cenário de intervalo fixo; sem esta opção, usa a semana atual.')
    p.add_argument('--realtime', action='store_true')
    p.add_argument('--site', choices=list(SITES), help='Fixa um local; o cenário semanal alterna as três estufas por padrão.')
    p.add_argument('--preview', action='store_true', help='Mostra os registros sem autenticar ou gravar no banco.')
    args = p.parse_args()
    if args.count <= 0:
        p.error('--count deve ser maior que zero')
    if not math.isfinite(args.interval) or args.interval <= 0:
        p.error('--interval deve ser finito e maior que zero')
    if args.realtime and args.start:
        p.error('--start não pode ser usado com --realtime')
    import os
    base = os.getenv('MEASUREMENTS_URL', 'http://measurements:8000')
    rng = random.Random(args.seed)
    start = timestamp(args.start) if args.start else None
    pressure = 1013.25
    weekly = list(weekly_readings(args.count, args.seed, args.site)) if not start and not args.realtime else None
    token = None if args.preview else service_token('simulator', 'measurements:write')
    for n in range(args.count):
        site = args.site or 'estufa-01'
        if weekly is not None:
            body = weekly[n]
        else:
            at = utcnow() if args.realtime else start+timedelta(seconds=n*args.interval)
            capture = scenario_capture(args.seed, site, at, args.interval)
            pressure = min(1030, max(990, pressure+rng.uniform(-0.05, 0.05)))
            body = {'site_id': site, 'sensor_id': 'bme280-simulado-01', 'captured_at': at.isoformat(), 'capture_id': capture, 'source': 'simulated' if args.realtime else 'simulated_scenario', 'temperature_c': round(rng.uniform(20, 30), 2), 'humidity_pct': round(rng.uniform(40, 80), 2), 'pressure_hpa': round(pressure, 2)}
        display_time = timestamp(body['captured_at']).astimezone(LOCAL_ZONE).strftime('%d/%m/%Y %H:%M:%S')
        summary = f"{n+1}/{args.count}: {body['site_id']} {display_time} | {body['temperature_c']} °C | {body['humidity_pct']} % | {body['pressure_hpa']} hPa"
        if args.preview:
            print(summary, flush=True)
            continue
        for attempt in range(3):
            try:
                response = requests.post(base+'/readings', json=body, headers={'Authorization': 'Bearer '+token, 'Idempotency-Key': body['capture_id']}, timeout=10)
                if response.status_code == 401:
                    token = service_token('simulator', 'measurements:write')
                    continue
                response.raise_for_status()
                break
            except requests.RequestException:
                if attempt == 2: raise
                time.sleep(attempt+1)
        else: raise RuntimeError('Autenticação falhou repetidamente')
        print(summary, flush=True)
        if args.realtime and n+1 < args.count: time.sleep(args.interval)

if __name__ == '__main__': main()
