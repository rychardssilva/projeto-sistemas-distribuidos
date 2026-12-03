import argparse
import math
import random
import secrets
import time
import uuid
from datetime import datetime, time as clock_time, timedelta
from zoneinfo import ZoneInfo
import requests
from common.domain import timestamp, utcnow
from common.http import service_token
from common.sites import SITES
from common.sites import normalize_site_id

# Rio de Janeiro usa a zona IANA America/Sao_Paulo; o nome técnico não é o local da coleta.
LOCAL_ZONE = ZoneInfo('America/Sao_Paulo')


def weekly_readings(count=10, seed=None, site=None, now=None):
    """Sorteia um novo cenário semanal, com várias leituras por local para os gráficos."""
    today = (now or utcnow()).astimezone(LOCAL_ZONE).date()
    monday = today - timedelta(days=today.weekday())
    if not 1 <= count <= 50000: raise ValueError('A quantidade deve estar entre 1 e 50000')
    seed = secrets.randbits(128) if seed is None else seed
    rng = random.Random(seed)
    number = 1 if site or count < 4 else rng.randint(2, min(len(SITES), count//2))
    locations = [site] if site else rng.sample(list(SITES), number)
    # Pelo menos duas amostras por local quando a quantidade permite. Os excedentes são sorteados.
    counts = [min(2, count)]*number
    for _ in range(count-sum(counts)): counts[rng.randrange(number)] += 1
    beginning = datetime.combine(monday, clock_time.min, tzinfo=LOCAL_ZONE)
    rows = []
    for location, quantity in zip(locations, counts):
        # Um início aleatório em qualquer dia/horário; amostras próximas permitem desenhar curvas.
        offsets = [0]
        for _ in range(quantity-1): offsets.append(offsets[-1]+rng.randint(60, 900))
        # Quantidades grandes usam instantes distintos distribuídos pela semana inteira.
        if offsets[-1] >= 7*86400:
            offsets = sorted(rng.sample(range(7*86400), quantity))
        start = rng.randrange(7*86400-offsets[-1])
        for offset in offsets:
            at = beginning+timedelta(seconds=start+offset)
            capture = str(uuid.uuid5(uuid.NAMESPACE_URL, f'bme280-week-v2/{seed}/{location}/{at.isoformat()}'))
            rows.append({'site_id': location, 'sensor_id': 'bme280-simulado-'+location, 'captured_at': at.isoformat(), 'capture_id': capture, 'source': 'simulated_scenario', 'temperature_c': round(rng.uniform(16.5, 33.5), 2), 'humidity_pct': round(rng.uniform(35, 90), 2), 'pressure_hpa': round(rng.uniform(995, 1025), 2)})
    yield from sorted(rows, key=lambda row: (row['captured_at'], row['site_id']))

def scenario_capture(seed, site, at, interval):
    # Preserva as chaves do cenário padrão e separa cenários com cadências diferentes.
    scenario = 'bme280-v3' if interval == 10 else f'bme280-v3-interval-{float(interval).hex()}'
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f'{scenario}/{seed}/{site}/{at.isoformat()}'))


def demo_reading(site, scenario, number, seed, now=None):
    """Leitura fictícia no instante do envio, com sensor estável por local."""
    rng=random.Random(f'{seed}/{site}/{number}')
    values={'high':[(33,75,1025),(34,80,1028)],'low':[(18,30,990),(17,25,985)],'recovery':[(25,55,1010),(26,60,1012)]}
    temperature,humidity,pressure=values[scenario][number%2] if scenario in values else (round(rng.uniform(23,28),2),round(rng.uniform(50,65),2),round(rng.uniform(1005,1015),2))
    at=now or utcnow()
    return {'site_id':site,'sensor_id':'bme280-demo-'+site,'captured_at':at.isoformat(),'capture_id':str(uuid.uuid5(uuid.NAMESPACE_URL,f'demo/{seed}/{site}/{at.isoformat()}/{number}')),'source':'simulated','temperature_c':temperature,'humidity_pct':humidity,'pressure_hpa':pressure}

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--count', type=int, default=10)
    p.add_argument('--seed', type=int, help='Opcional: fixa um cenário reproduzível; sem esta opção, cada execução gera dados novos.')
    p.add_argument('--interval', type=float, default=10)
    p.add_argument('--start', help='Início com fuso para um cenário de intervalo fixo; sem esta opção, usa a semana atual.')
    p.add_argument('--realtime', action='store_true')
    p.add_argument('--demo', action='store_true',help='Apresentação: envia leituras no horário atual, para associar fotos e testar alertas.')
    p.add_argument('--time-test',action='store_true',help='Gera o lote imediatamente: começa agora e avança os horários conforme --interval. Pode criar datas futuras.')
    p.add_argument('--scenario',choices=('normal','high','low','recovery'),default='normal',help='Com --demo: normal, acima dos limites de teste, abaixo ou normalização.')
    p.add_argument('--site', help='Identificador do local já cadastrado. Padrão da demonstração: estufa-01.')
    p.add_argument('--preview', action='store_true', help='Mostra os registros sem autenticar ou gravar no banco.')
    args = p.parse_args()
    if args.site:
        try:args.site=normalize_site_id(args.site)
        except ValueError:p.error('Identificador de local inválido')
    if args.scenario!='normal' and not args.demo:p.error('--scenario exige --demo')
    if args.time_test and (args.demo or args.realtime or args.start):p.error('--time-test não combina com --demo, --realtime ou --start')
    if args.demo:args.realtime=True
    if not 1 <= args.count <= 50000:
        p.error('--count deve estar entre 1 e 50000')
    if not math.isfinite(args.interval) or args.interval <= 0:
        p.error('--interval deve ser finito e maior que zero')
    if args.realtime and args.start:
        p.error('--start não pode ser usado com --realtime')
    import os
    base = os.getenv('MEASUREMENTS_URL', 'http://measurements:8000')
    seed = secrets.randbits(128) if args.seed is None else args.seed
    rng = random.Random(seed)
    start = timestamp(args.start) if args.start else utcnow() if args.time_test else None
    if args.time_test:
        try:last=start+timedelta(seconds=(args.count-1)*args.interval)
        except OverflowError:p.error('Intervalo grande demais para o teste de horários')
        if start.astimezone(LOCAL_ZONE).date()!=last.astimezone(LOCAL_ZONE).date():
            p.error('O teste deve permanecer na data de hoje. Diminua --count ou --interval para não atravessar a meia-noite.')
    pressure = 1013.25
    weekly = list(weekly_readings(args.count, seed, args.site)) if not start and not args.realtime else None
    token = None if args.preview else service_token('simulator', 'measurements:write')
    for n in range(args.count):
        site = args.site or 'estufa-01'
        if weekly is not None:
            body = weekly[n]
        else:
            at = utcnow() if args.realtime else start+timedelta(seconds=n*args.interval)
            capture = scenario_capture(seed, site, at, args.interval)
            pressure = min(1030, max(990, pressure+rng.uniform(-0.05, 0.05)))
            body = {'site_id': site, 'sensor_id': 'bme280-simulado-01', 'captured_at': at.isoformat(), 'capture_id': capture, 'source': 'simulated' if args.realtime else 'simulated_scenario', 'temperature_c': round(rng.uniform(20, 30), 2), 'humidity_pct': round(rng.uniform(40, 80), 2), 'pressure_hpa': round(pressure, 2)}
            if args.demo:body=demo_reading(site,args.scenario,n,seed,at)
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
