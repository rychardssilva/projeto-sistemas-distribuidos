"""Interrompe apenas os contêineres deste projeto; sempre os reinicia nos blocos finally."""
from scripts.support import evidence_dir, evidence_file
from scripts.test_artifacts import clean_test_data
import hashlib
import json
import subprocess
import time
import uuid
from pathlib import Path
import requests
from scripts.support import config
from scripts.support import api_token

def dc(*args):
    subprocess.run(['docker', 'compose', *args], check=True, stdout=subprocess.DEVNULL)

@clean_test_data
def main():
    env = config()
    base = env['PUBLIC_URL']
    client = requests.Session()
    client.headers['Authorization'] = 'Bearer '+api_token(env)
    results = []
    def check(name, condition):
        assert condition, name
        results.append(name)
        print('PASS '+name, flush=True)
    def ready(service):
        route = {'media': '/api/midia/images', 'measurements': '/api/medicoes/readings', 'analysis': '/api/analises/jobs'}[service]
        for _ in range(90):
            try:
                if client.get(base+route, timeout=5).status_code == 200: return
            except requests.RequestException: pass
            time.sleep(2)
        raise RuntimeError('Service did not recover: '+service)
    dc('stop', 'auth')
    try:
        check('auth unavailable denies access with 503', client.get(base+'/api/medicoes/readings', timeout=10).status_code == 503)
    finally: dc('start', 'auth')
    ready('measurements')
    fixture = Path('tests/fixtures/fixture-02.png').read_bytes()
    key = 'failure-test-'+uuid.uuid4().hex
    def upload():
        return client.post(base+'/api/midia/images', headers={'Idempotency-Key': key}, data={'site_id': 'estufa-01', 'captured_at': '2026-11-14T15:00:00-03:00', 'source': 'synthetic_fixture'}, files={'image': ('fixture.png', fixture, 'image/png')}, timeout=30)
    dc('stop', 'seaweedfs')
    try: check('S3 failure never reports ready', upload().status_code == 503)
    finally: dc('start', 'seaweedfs')
    response = None
    for _ in range(90):
        response = upload()
        if response.status_code in (200, 201): break
        time.sleep(2)
    response.raise_for_status()
    photo = response.json()
    check('failed upload resumes with same key', photo['status'] == 'ready')
    check('upload replay keeps image ID', upload().json()['image_id'] == photo['image_id'])
    dc('stop', 'analysis-worker')
    try:
        # Usa uma foto nova: a anterior pode ter sido analisada automaticamente.
        key = 'queued-test-'+uuid.uuid4().hex
        response = upload()
        response.raise_for_status()
        photo = response.json()
        result = client.post(base+'/api/analises/jobs', json={'image_id': photo['image_id']}, timeout=15)
        result.raise_for_status()
        job_id = result.json()['job_id']
        check('worker stopped: task durably queued', result.json()['status'] == 'queued')
        repeat = client.post(base+'/api/analises/jobs', json={'image_id': photo['image_id']}, timeout=15)
        check('job idempotency', repeat.json()['job_id'] == job_id)
    finally: dc('start', 'analysis-worker')
    for _ in range(100):
        job = client.get(base+'/api/analises/jobs/'+job_id, timeout=10).json()
        if job['status'] in ('succeeded', 'failed'): break
        time.sleep(2)
    check('worker resumes and persists real result', job['status'] == 'succeeded')
    before = client.get(base+'/api/medicoes/readings?limit=1', timeout=10).json()['total']
    dc('restart', 'measurements', 'influxdb', 'mongodb', 'media', 'seaweedfs', 'analysis')
    ready('measurements')
    ready('media')
    ready('analysis')
    check('measurements persist after database restart', client.get(base+'/api/medicoes/readings?limit=1', timeout=15).json()['total'] == before)
    for _ in range(90):
        response = client.get(base+'/api/midia/images/'+photo['image_id']+'/content', timeout=20)
        if response.ok: break
        time.sleep(2)
    check('S3 bytes persist after restart', hashlib.sha256(response.content).digest() == hashlib.sha256(fixture).digest())
    check('analysis persists after restart', client.get(base+'/api/analises/jobs/'+job_id, timeout=10).json()['status'] == 'succeeded')
    evidence_file('failures.json').write_text(json.dumps({'checks': results, 'count': len(results)}, indent=2))

if __name__ == '__main__': main()
