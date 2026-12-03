"""Testa confirmações interrompidas e encerramento real do worker em registros isolados de teste."""
from scripts.test_artifacts import clean_test_data
from scripts.support import evidence_dir, evidence_file
import hashlib
import json
import subprocess
import time
import uuid
from pathlib import Path
import requests
from scripts.support import api_token
from scripts.support import config

def inside(service, code):
    result = subprocess.run(['docker', 'compose', 'exec', '-T', service, 'python'], input=code, text=True, capture_output=True, check=True)
    return result.stdout.strip()

def dc(*args): subprocess.run(['docker', 'compose', *args], check=True, stdout=subprocess.DEVNULL)

@clean_test_data
def main():
    env = config()
    base = env['PUBLIC_URL']
    session = requests.Session()
    session.headers['Authorization'] = 'Bearer '+api_token(env)
    evidence = []
    def check(name, condition):
        assert condition, name
        evidence.append(name)
        print('PASS '+name, flush=True)
    key = 'recovery-'+uuid.uuid4().hex
    body = {'site_id': 'estufa-01', 'sensor_id': 'recovery-test', 'captured_at': '2026-11-14T15:00:03-03:00', 'temperature_c': 22, 'pressure_hpa': 1013.25, 'humidity_pct': 55, 'source': 'simulated_scenario'}
    response = session.post(base+'/api/medicoes/readings', headers={'Idempotency-Key': key}, json=body, timeout=15)
    response.raise_for_status()
    mid = response.json()['measurement_id']
    inside('measurements', f"from services.measurements.store import control_db\nwith control_db() as d: d.execute('DELETE FROM ingestions WHERE measurement_id=?',({mid!r},))\n")
    replay = session.post(base+'/api/medicoes/readings', headers={'Idempotency-Key': key}, json=body, timeout=15)
    count = inside('measurements', f"from services.measurements.store import InfluxStore\nprint(len(InfluxStore().readings(measurement_id={mid!r})))\n")
    check('recovery between time-series write and confirmation', replay.json()['measurement_id'] == mid and count == '1')
    photo = Path('tests/fixtures/fixture-04.png').read_bytes()
    response = session.post(base+'/api/midia/images', headers={'Idempotency-Key': key}, data={'site_id': 'estufa-01', 'captured_at': '2026-11-14T15:00:00-03:00', 'source': 'synthetic_fixture'}, files={'image': ('recovery.png', photo, 'image/png')}, timeout=20)
    response.raise_for_status()
    image_id = response.json()['image_id']
    inside('media', f"from common.http import database\ndatabase('media').images.update_one({{'image_id':{image_id!r}}},{{'$set':{{'status':'uploading'}}}})\n")
    dc('exec', '-T', 'media', 'flask', '--app', 'services.media.app', 'reconcile')
    check('reconciliation after object write before metadata confirmation', session.get(base+'/api/midia/images/'+image_id, timeout=10).json()['status'] == 'ready')
    dc('stop', 'analysis-worker')
    try:
        # A foto da reconciliação já pode estar concluída pela análise automática.
        response = session.post(base+'/api/midia/images', headers={'Idempotency-Key': 'worker-recovery-'+uuid.uuid4().hex}, data={'site_id': 'estufa-01', 'captured_at': '2026-11-14T15:00:00-03:00', 'source': 'synthetic_fixture'}, files={'image': ('recovery.png', photo, 'image/png')}, timeout=20)
        response.raise_for_status()
        image_id = response.json()['image_id']
        job = session.post(base+'/api/analises/jobs', json={'image_id': image_id}, timeout=15)
        job.raise_for_status()
        job_id = job.json()['job_id']
        dc('start', 'analysis-worker')
        old_owner = None
        for _ in range(600):
            state = session.get(base+'/api/analises/jobs/'+job_id, timeout=5).json()
            if state['status'] == 'running':
                old_owner = state['lease_owner']
                dc('kill', '-s', 'SIGKILL', 'analysis-worker')
                break
            time.sleep(0.05)
        check('worker interrupted during actual running task', old_owner is not None)
        dc('start', 'analysis-worker')
        for _ in range(120):
            state = session.get(base+'/api/analises/jobs/'+job_id, timeout=10).json()
            if state['status'] in ('succeeded', 'failed'): break
            time.sleep(1)
        check('expired lease recovered after worker death', state['status'] == 'succeeded' and state['attempts'] >= 2)
        modified = inside('analysis', f"from common.http import database\nr=database('analysis').jobs.update_one({{'job_id':{job_id!r},'lease_owner':{old_owner!r},'status':'running'}},{{'$set':{{'error_code':'stale-writer-test'}}}})\nprint(r.modified_count)\n")
        check('stale worker cannot overwrite new result', modified == '0')
    finally: dc('start', 'analysis-worker')
    evidence_file('recovery.json').write_text(json.dumps({'checks': evidence, 'job_id': job_id, 'attempts': state['attempts']}, indent=2))

if __name__ == '__main__': main()
