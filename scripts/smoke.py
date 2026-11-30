"""Integração HTTP real pelo Nginx. Segredos são lidos localmente, nunca exibidos."""
from scripts.test_artifacts import clean_test_data
import concurrent.futures
import hashlib
import io
import json
import re
import time
import uuid
from pathlib import Path
import requests
from PIL import Image

from scripts.support import ROOT, config, csrf, evidence_file



def login(base, username, password):
    browser = requests.Session()
    response = browser.get(base+'/login'+('?profile=reader' if username == 'leitor' else ''), timeout=15)
    response = browser.post(response.url, data={'csrf': csrf(response), 'username': username, 'password': password}, timeout=15)
    assert 'Autorizar acesso' in response.text, f'Consent failed: {response.status_code}'
    response = browser.post(response.url, data={'csrf': csrf(response), 'approve': 'yes'}, timeout=20)
    assert response.status_code == 200 and 'O ambiente' in response.text, f'Dashboard failed: {response.status_code} {response.text[:200]}'
    return browser

@clean_test_data
def main():
    env = config()
    base = env['PUBLIC_URL']
    for _ in range(30):
        try:
            if all(requests.get(base+route, timeout=5).status_code == 401 for route in ['/api/medicoes/readings', '/api/midia/images', '/api/analises/jobs']):
                break
        except requests.RequestException:
            pass
        time.sleep(2)
    else:
        raise RuntimeError('APIs did not become ready behind Nginx within the bounded startup window')
    evidence = []
    def check(name, condition):
        assert condition, name
        evidence.append(name)
        print('PASS '+name)
    for route in ['/api/medicoes/readings', '/api/midia/images', '/api/analises/jobs']:
        check('unauthenticated '+route, requests.get(base+route, timeout=10).status_code == 401)
    check('introspection hidden', requests.post(base+'/auth/oauth/introspect', timeout=10).status_code == 404)
    operator = login(base, 'operador', env['OPERATOR_PASSWORD'])
    check('operator login PKCE and dashboard', True)
    for route in ['/readings', '/images']:
        check('page '+route, operator.get(base+route, timeout=15).status_code == 200)
    check('invalid state', operator.get(base+'/callback?state=invalid', timeout=10).status_code == 400)
    reader = login(base, 'leitor', env['READER_PASSWORD'])
    page = reader.get(base+'/images', timeout=15)
    check('reader actions hidden', 'Enviar fotografia' not in page.text)
    denied = reader.post(base+'/images', data={'csrf': csrf(page), 'upload_key': str(uuid.uuid4()), 'site_id': 'estufa-01', 'captured_at': '2026-11-14T15:00:00-03:00', 'source': 'synthetic_fixture', 'capture_id': ''}, files={'image': ('fixture.png', (ROOT/'tests/fixtures/fixture-01.png').read_bytes(), 'image/png')}, timeout=20)
    check('reader write forbidden by API', denied.status_code == 403)
    token_response = requests.post(base+'/auth/oauth/token', auth=('simulator', env['SIMULATOR_SECRET']), data={'grant_type': 'client_credentials', 'scope': 'measurements:write'}, timeout=10)
    token_response.raise_for_status()
    token = token_response.json()['access_token']
    headers = {'Authorization': 'Bearer '+token, 'Idempotency-Key': 'smoke-'+uuid.uuid4().hex}
    check('simulator cannot read media', requests.get(base+'/api/midia/images', headers=headers, timeout=10).status_code == 403)
    body = {'site_id': 'estufa-01', 'sensor_id': 'smoke', 'captured_at': '2026-11-14T15:00:00-03:00', 'temperature_c': 24.5, 'pressure_hpa': 1013.25, 'humidity_pct': 60, 'source': 'simulated_scenario'}
    def write(): return requests.post(base+'/api/medicoes/readings', headers=headers, json=body, timeout=20)
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool: responses = list(pool.map(lambda _: write(), range(4)))
    check('concurrent idempotent ingestion', all(r.status_code in (200, 201) for r in responses) and len({r.json()['measurement_id'] for r in responses}) == 1)
    conflict = requests.post(base+'/api/medicoes/readings', headers=headers, json={**body, 'humidity_pct': 61}, timeout=10)
    check('idempotency conflict', conflict.status_code == 409)
    page = operator.get(base+'/images', timeout=15)
    key = re.search(r'name="upload_key" value="([^"]+)"', page.text).group(1)
    photo = (ROOT/'tests/fixtures/fixture-01.png').read_bytes()
    upload = operator.post(base+'/images', data={'csrf': csrf(page), 'upload_key': key, 'site_id': 'estufa-01', 'captured_at': body['captured_at'], 'source': 'synthetic_fixture', 'capture_id': ''}, files={'image': ('fixture.png', photo, 'image/png')}, timeout=30)
    if upload.status_code != 200:
        print('Upload failure status:', upload.status_code, 'request_id:', upload.headers.get('X-Request-ID'))
    check('upload and collection detail', upload.status_code == 200 and '/images/' in upload.url and 'Associação temporal' in upload.text)
    check('private content preserves SHA256', hashlib.sha256(operator.get(upload.url+'/content', timeout=15).content).digest() == hashlib.sha256(photo).digest())
    check('anonymous web content denied', requests.get(upload.url+'/content', timeout=10).status_code == 401)
    for attempt in range(90):
        result = operator.get(upload.url, timeout=20)
        if 'class="card analysis-card analysis-succeeded"' in result.text: break
        if 'class="card analysis-card analysis-failed"' in result.text: raise AssertionError('Analysis failed; inspect worker diagnostics')
        time.sleep(2)
    # Concluir sem texto é válido: a seção fica oculta quando não há leitura confiável.
    # A precisão do OCR é verificada separadamente com placas de texto conhecido.
    check('real vision processing completed', 'class="card analysis-card analysis-succeeded"' in result.text)
    check('token absent from HTML', token not in result.text and 'access_token' not in result.text)
    logout = operator.post(base+'/logout', data={'csrf': csrf(result)}, timeout=15)
    logout = operator.post(logout.url, data={'csrf': csrf(logout), 'approve': 'yes'}, timeout=15)
    check('logout clears both sessions', 'Entrar como operador' in logout.text)
    evidence_file('smoke.json').write_text(json.dumps({'checks': evidence, 'count': len(evidence), 'fixture': 'synthetic, not a real photograph'}, indent=2), encoding='utf-8')

if __name__ == '__main__': main()
