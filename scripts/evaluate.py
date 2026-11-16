"""Envia o conjunto declarado e registra métricas reais de inferência pelas APIs OAuth."""
import base64
import argparse
import hashlib
import json
import secrets
import time
from pathlib import Path
from urllib.parse import urlencode, urlsplit, parse_qs
import requests
from scripts.smoke import config, csrf

def api_token(env):
    base = env['PUBLIC_URL']
    browser = requests.Session()
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=')
    url = base+'/auth/oauth/authorize?'+urlencode({'response_type': 'code', 'client_id': 'web', 'redirect_uri': base+'/callback', 'scope': 'measurements:read measurements:write media:read media:write analysis:read analysis:write', 'state': 'evaluation', 'code_challenge': challenge, 'code_challenge_method': 'S256'})
    page = browser.get(url, timeout=10)
    page = browser.post(page.url, data={'csrf': csrf(page), 'username': 'operador', 'password': env['OPERATOR_PASSWORD']}, timeout=10)
    response = browser.post(page.url, data={'csrf': csrf(page), 'approve': 'yes'}, allow_redirects=False, timeout=10)
    code = parse_qs(urlsplit(response.headers['Location']).query)['code'][0]
    result = browser.post(base+'/auth/oauth/token', auth=('web', env['WEB_CLIENT_SECRET']), data={'grant_type': 'authorization_code', 'code': code, 'redirect_uri': base+'/callback', 'code_verifier': verifier}, timeout=10)
    result.raise_for_status()
    return result.json()['access_token']

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--fresh', action='store_true', help='Create new images/jobs instead of reusing the evaluation IDs')
    args = parser.parse_args()
    run_key = 'evaluation-'+secrets.token_hex(8) if args.fresh else 'scene-evaluation-v2'
    env = config()
    base = env['PUBLIC_URL']
    session = requests.Session()
    session.headers['Authorization'] = 'Bearer '+api_token(env)
    rows = json.loads(Path('datasets/demo/manifest.json').read_text(encoding='utf-8'))
    results = []
    for item in rows:
        with open(Path('datasets/demo')/item['file'], 'rb') as file:
            response = session.post(base+'/api/midia/images', headers={'Idempotency-Key': run_key+'-'+item['file']}, data={'site_id': 'estufa-01', 'captured_at': item['captured_at'], 'source': 'synthetic_fixture'}, files={'image': (item['file'], file, 'image/png')}, timeout=30)
        response.raise_for_status()
        photo = response.json()
        job = session.post(base+'/api/analises/jobs', json={'image_id': photo['image_id']}, timeout=15)
        job.raise_for_status()
        job_id = job.json()['job_id']
        for _ in range(120):
            response = session.get(base+'/api/analises/jobs/'+job_id, timeout=15)
            response.raise_for_status()
            state = response.json()
            if state['status'] in ('failed', 'succeeded'): break
            time.sleep(2)
        record = {'file': item['file'], 'expected': item.get('scene_expected_state', 'texto reconhecido' if item.get('expected_text', '').strip() else 'sem texto reconhecido'), 'image_id': photo['image_id'], 'job': state}
        results.append(record)
        print(item['file'], state['status'], state.get('result', {}).get('ocr', {}).get('state', ''), flush=True)
    correct = sum(r['job'].get('result', {}).get('ocr', {}).get('state') == r['expected'] for r in results)
    output = {'dataset_type': 'synthetic fixtures, not photographic accuracy', 'fresh_jobs': args.fresh, 'run_key': run_key, 'correct': correct, 'total': len(results), 'results': results}
    Path('docs/evidencias/evaluation.json').write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'Label agreement on synthetic fixtures: {correct}/{len(results)}')
    if not results or correct != len(results) or any(r['job']['status'] != 'succeeded' for r in results):
        raise SystemExit('Evaluation failed: inspect persisted results and expected labels')

if __name__ == '__main__': main()
