import json
import time
from pathlib import Path
import requests
from scripts.smoke import config
from scripts.evaluate import api_token

def main():
    env = config()
    client = requests.Session()
    client.headers['Authorization'] = 'Bearer '+api_token(env)
    base = env['PUBLIC_URL']
    manifest = json.loads(Path('datasets/demo/real-photo-manifest.json').read_text())
    with open('datasets/demo/'+manifest['file'], 'rb') as photo:
        response = client.post(base+'/api/midia/images', headers={'Idempotency-Key': 'real-cc0-plant-v1'}, data={'site_id': 'estufa-01', 'captured_at': manifest['scenario_time'], 'source': 'reused_demo'}, files={'image': (manifest['file'], photo, 'image/jpeg')}, timeout=30)
    response.raise_for_status()
    response = client.post(base+'/api/analises/jobs', json={'image_id': response.json()['image_id']}, timeout=15)
    response.raise_for_status()
    job_id = response.json()['job_id']
    for _ in range(120):
        job = client.get(base+'/api/analises/jobs/'+job_id, timeout=15).json()
        if job['status'] in ('failed', 'succeeded'): break
        time.sleep(2)
    Path('docs/evidencias/real-photo.json').write_text(json.dumps({'provenance': manifest, 'job': job}, ensure_ascii=False, indent=2), encoding='utf-8')
    assert job['status'] == 'succeeded', job.get('error_code')
    print('Real photograph processed:', [(d['class'], round(d['confidence'], 3)) for d in job['result']['detections']], 'duration', job['result']['duration_seconds'])

if __name__ == '__main__': main()
