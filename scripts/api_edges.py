"""Testa casos extremos reais da API, envios e tarefas concorrentes e limites temporais."""
from scripts.test_artifacts import clean_test_data
from scripts.support import evidence_dir, evidence_file
import concurrent.futures
import io
import json
import uuid
from pathlib import Path
import requests
from PIL import Image
from scripts.support import api_token
from scripts.support import config

@clean_test_data
def main():
    env = config()
    base = env['PUBLIC_URL']
    token = api_token(env)
    headers = {'Authorization': 'Bearer '+token}
    checks = []
    def check(name, condition):
        assert condition, name
        checks.append(name)
        print('PASS '+name, flush=True)
    body = {'site_id': 'estufa-01', 'sensor_id': 'edges', 'captured_at': '2026-01-01T00:00:00+00:00', 'source': 'simulated_scenario', 'temperature_c': 25, 'pressure_hpa': 1013.25, 'humidity_pct': 50}
    def reading(data, key=None): return requests.post(base+'/api/medicoes/readings', json=data, headers={**headers, 'Idempotency-Key': key or uuid.uuid4().hex}, timeout=15)
    check('timezone required by HTTP API', reading({**body, 'captured_at': '2026-01-01T00:00:00'}).status_code == 400)
    check('humidity bounded', reading({**body, 'humidity_pct': 101}).status_code == 400)
    for field in ('temperature_c', 'humidity_pct', 'pressure_hpa'):
        for sign in (1, -1):
            response = reading({**body, field: sign*10**400})
            check('huge integer rejected '+field+' '+str(sign), response.status_code == 400 and response.json()['code'] == 'invalid_request' and response.json()['request_id'] == response.headers.get('X-Request-ID'))
    for route in ('/api/medicoes/readings', '/api/midia/images', '/api/analises/jobs'):
        response = requests.get(base+route, params={'offset': 10**100}, headers=headers, timeout=15)
        check('huge pagination offset rejected '+route, response.status_code == 400 and response.json()['code'] == 'invalid_request')
    for value in (None, [], 123, {'$ne': None}):
        check('vase type rejected '+repr(value), reading({**body, 'site_id': value}).status_code == 400)
    for value in ([], 'invalid', 123):
        check('JSON object required '+repr(value), reading(value).status_code == 400)
    for value in (123, None, [], {}):
        response = requests.post(base+'/api/analises/jobs', headers=headers, json={'image_id': value}, timeout=15)
        check('image UUID type rejected '+repr(value), response.status_code == 400)
    for value in ('0001-01-01T00:00:00Z', '9999-12-31T23:59:59Z', '0001-01-01T00:00:00+03:00'):
        response = requests.get(base+'/api/medicoes/nearest', headers=headers, params={'site_id': 'estufa-01', 'captured_at': value}, timeout=15)
        check('extreme date rejected '+value, response.status_code == 400)
    check('booleans rejected as readings', reading({**body, 'temperature_c': True}).status_code == 400)
    bad = requests.post(base+'/api/medicoes/readings', data=json.dumps({**body, 'temperature_c': float('nan')}), headers={**headers, 'Idempotency-Key': uuid.uuid4().hex, 'Content-Type': 'application/json'}, timeout=15)
    check('NaN rejected', bad.status_code == 400)
    check('pagination upper bound', requests.get(base+'/api/medicoes/readings?limit=101', headers=headers, timeout=10).status_code == 400)
    first = reading({**body, 'capture_id': 'edges-shared'}, 'edges-environment-2026-01-01-0')
    first.raise_for_status()
    later = reading({**body, 'captured_at': '2026-01-01T00:00:10+00:00'}, 'edges-environment-2026-01-01-10')
    later.raise_for_status()
    def nearest(seconds, vase='estufa-01', capture=None):
        response = requests.get(base+'/api/medicoes/nearest', headers=headers, params={'site_id': vase, 'captured_at': f'2026-01-01T00:00:{seconds:02d}+00:00', 'capture_id': capture, 'window': 5}, timeout=10)
        response.raise_for_status()
        return response.json()
    for seconds in (0, 3, 5): check('nearest boundary '+str(seconds), nearest(seconds)['measurement']['measurement_id'] == first.json()['measurement_id'])
    check('nearest chooses later when closer', nearest(6)['measurement']['measurement_id'] == later.json()['measurement_id'])
    check('different vase never matched', nearest(0, '02')['measurement'] is None)
    check('outside window returns none', nearest(16)['measurement'] is None)
    check('capture ID cannot bypass time window', nearest(20, capture='edges-shared')['measurement'] is None)
    meta = {'site_id': 'estufa-01', 'captured_at': body['captured_at'], 'source': 'synthetic_fixture'}
    key = 'edges-upload-'+uuid.uuid4().hex
    photo = Path('tests/fixtures/fixture-01.png').read_bytes()
    oversized_capture = requests.post(base+'/api/midia/images', headers={**headers, 'Idempotency-Key': key+'-capture'}, data={**meta, 'capture_id': 'x'*129}, files={'image': ('photo.png', photo, 'image/png')}, timeout=30)
    check('photo capture ID length bounded', oversized_capture.status_code == 400)
    def upload(data, idem=key): return requests.post(base+'/api/midia/images', headers={**headers, 'Idempotency-Key': idem}, data=meta, files={'image': ('photo.png', data, 'image/png')}, timeout=30)
    check('invalid image HTTP rejection', upload(b'not png', key+'-invalid').status_code == 400)
    jpeg = io.BytesIO()
    Image.new('RGB', (100, 100)).save(jpeg, format='JPEG')
    check('truncated JPEG rejected before storage', upload(jpeg.getvalue()[:-10], key+'-truncated').status_code == 400)
    check('10 MiB HTTP rejection', upload(b'x'*(10*1024*1024+1), key+'-size').status_code == 413)
    bomb = io.BytesIO()
    Image.new('1', (5000, 4001)).save(bomb, format='PNG')
    check('20 megapixel rejection', upload(bomb.getvalue(), key+'-pixels').status_code == 400)
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        uploads = list(pool.map(lambda _: upload(photo), range(4)))
    check('concurrent upload creates one image', all(r.status_code in (200, 201) for r in uploads) and len({r.json()['image_id'] for r in uploads}) == 1)
    image_id = uploads[0].json()['image_id']
    def job(): return requests.post(base+'/api/analises/jobs', headers=headers, json={'image_id': image_id}, timeout=15)
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool: jobs = list(pool.map(lambda _: job(), range(4)))
    check('concurrent jobs create one task', all(r.status_code in (200, 202) for r in jobs) and len({r.json()['job_id'] for r in jobs}) == 1)
    missing = requests.post(base+'/api/analises/jobs', headers=headers, json={'image_id': str(uuid.uuid4())}, timeout=15)
    check('analysis refuses missing photo', missing.status_code == 404)
    invalid_version = requests.post(base+'/api/analises/jobs', headers=headers, json={'image_id': image_id, 'pipeline_version': 'not-installed'}, timeout=15)
    check('analysis refuses unavailable pipeline version', invalid_version.status_code == 400)
    evidence_file('api-edges.json').write_text(json.dumps({'checks': checks, 'count': len(checks)}, indent=2))

if __name__ == '__main__': main()
