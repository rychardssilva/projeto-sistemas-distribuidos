"""Verifica indisponibilidade temporária real da mídia e histórico de versões do processamento."""
from scripts.support import evidence_dir, evidence_file
from scripts.test_artifacts import clean_test_data
import json
import os
import subprocess
import time
import uuid
from pathlib import Path
import requests
from scripts.support import api_token
from scripts.support import config

@clean_test_data
def main():
    config_values = config()
    base = config_values['PUBLIC_URL']
    session = requests.Session()
    session.headers['Authorization'] = 'Bearer '+api_token(config_values)
    evidence = []
    def dc(*args, environment=None): subprocess.run(['docker', 'compose', *args], env=environment, check=True, stdout=subprocess.DEVNULL)
    def check(name, ok):
        assert ok, name
        evidence.append(name)
        print('PASS '+name, flush=True)
    def wait(job_id):
        for _ in range(120):
            response = session.get(base+'/api/analises/jobs/'+job_id, timeout=10)
            if response.ok:
                job = response.json()
                if job['status'] in ('succeeded', 'failed'): return job
            time.sleep(1)
        raise TimeoutError('Pipeline lifecycle job did not finish')
    photo = Path('tests/fixtures/fixture-02.png').read_bytes()
    response = session.post(base+'/api/midia/images', headers={'Idempotency-Key': 'lifecycle-'+uuid.uuid4().hex}, data={'site_id': 'estufa-01', 'captured_at': '2026-11-14T15:00:00-03:00', 'source': 'synthetic_fixture'}, files={'image': ('lifecycle.png', photo, 'image/png')}, timeout=30)
    response.raise_for_status()
    image_id = response.json()['image_id']
    dc('stop', 'analysis-worker')
    try:
        response = session.post(base+'/api/analises/jobs', json={'image_id': image_id}, timeout=15)
        response.raise_for_status()
        first = response.json()['job_id']
        dc('stop', 'media')
        dc('start', 'analysis-worker')
        try:
            for _ in range(120):
                state = session.get(base+'/api/analises/jobs/'+first, timeout=10).json()
                if state['attempts'] >= 1 and state['status'] == 'queued': break
                time.sleep(0.1)
            check('media unavailable causes durable retry', state['status'] == 'queued' and state['attempts'] >= 1)
        finally: dc('start', 'media')
        state = wait(first)
        check('transient media outage recovers', state['status'] == 'succeeded' and state['attempts'] >= 2)
        version = 'yolov8n-ocr-validation-v2'
        environment = {**os.environ, 'PIPELINE_VERSION': version}
        dc('up', '-d', '--no-build', 'analysis', 'analysis-worker', environment=environment)
        for _ in range(60):
            response = session.post(base+'/api/analises/jobs', json={'image_id': image_id, 'pipeline_version': version}, timeout=15)
            if response.status_code in (200, 202): break
            time.sleep(1)
        response.raise_for_status()
        second = response.json()['job_id']
        check('new pipeline version creates new task', second != first)
        check('new pipeline version really processed', wait(second)['status'] == 'succeeded')
        history = session.get(base+'/api/analises/jobs', params={'image_id': image_id}, timeout=10).json()['items']
        check('previous version result preserved', {first, second}.issubset({j['job_id'] for j in history}) and session.get(base+'/api/analises/jobs/'+first, timeout=10).json()['status'] == 'succeeded')
    finally:
        dc('start', 'media')
        dc('up', '-d', '--no-build', 'analysis', 'analysis-worker')
    evidence_file('pipeline-lifecycle.json').write_text(json.dumps({'checks': evidence, 'image_id': image_id}, indent=2))

if __name__ == '__main__': main()
