"""Avalia separadamente fotos reais e imagens editadas por IA pelas APIs OAuth reais."""
from scripts.support import evidence_dir, evidence_file
import hashlib
import argparse
import json
import secrets
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
import requests
from scripts.support import api_token
from scripts.support import config

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--manifest', default='datasets/photos/manifest.json')
    parser.add_argument('--output', default=str(evidence_file('photo-evaluation.json')))
    args = parser.parse_args()
    manifest = Path(args.manifest).resolve()
    folder = manifest.parent
    rows = json.loads(manifest.read_text(encoding='utf-8'))
    if not isinstance(rows, list) or not rows: raise ValueError('Manifest must contain images')
    env = config()
    base = env['PUBLIC_URL']
    client = requests.Session()
    client.headers['Authorization'] = 'Bearer '+api_token(env)
    run = secrets.token_hex(8)
    records = []
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    for item in rows:
        path = (folder/item['file']).resolve()
        if not path.is_relative_to(folder): raise ValueError('Image must stay inside manifest directory')
        data = path.read_bytes()
        assert hashlib.sha256(data).hexdigest() == item['sha256']
        response = client.post(base+'/api/midia/images', headers={'Idempotency-Key': run+'-'+item['file']},
                               data={'site_id': item.get('site_id', 'estufa-01'), **{k: item[k] for k in ('captured_at', 'source')}},
                               files={'image': (item['file'], data, 'image/png' if item['file'].endswith('.png') else 'image/jpeg')}, timeout=30)
        response.raise_for_status()
        image_id = response.json()['image_id']
        response = client.post(base+'/api/analises/jobs', json={'image_id': image_id}, timeout=15)
        response.raise_for_status()
        job_id = response.json()['job_id']
        for _ in range(120):
            response = client.get(base+'/api/analises/jobs/'+job_id, timeout=15)
            response.raise_for_status()
            job = response.json()
            if job['status'] in ('succeeded', 'failed'): break
            time.sleep(2)
        result = job.get('result', {})
        present = any(d['class'] in ('vase', 'potted plant') for d in result.get('detections', []))
        records.append({'file': item['file'], 'kind': item['kind'], 'expected_target': item['expected_target_present'],
                        'detected_target': present, 'expected_state': item.get('scene_expected_state'),
                        'observed_state': result.get('ocr', {}).get('state'),
                        'detail_url': base+'/images/'+image_id, 'image_id': image_id, 'job': job})
        output.write_text(json.dumps({'run': run, 'records': records}, ensure_ascii=False, indent=2), encoding='utf-8')
        print(item['file'], job['status'], result.get('ocr', {}).get('state'), 'target='+str(present), flush=True)
    groups = {}
    for kind in sorted({r['kind'] for r in records}):
        group = [r for r in records if r['kind'] == kind]
        matrix = Counter()
        for r in group:
            if r['expected_target'] is None: continue
            matrix[('TP' if r['detected_target'] else 'FN') if r['expected_target'] else ('FP' if r['detected_target'] else 'TN')] += 1
        groups[kind] = {'total': len(group), 'technical_success': sum(r['job']['status'] == 'succeeded' for r in group),
                        'scene_state_annotated': sum(r['expected_state'] is not None for r in group), 'label_state_correct': sum(r['expected_state'] is not None and r['observed_state'] == r['expected_state'] for r in group),
                        'target_presence_confusion': {k: matrix[k] for k in ('TP', 'FN', 'FP', 'TN')},
                        'uncertain_target_excluded': sum(r['expected_target'] is None for r in group)}
    report = {'run': run, 'finished_at_utc': datetime.now(timezone.utc).isoformat(), 'fresh_jobs': True,
              'groups': groups, 'records': records, 'limits': 'Convenience sample; generic scene OCR; historical label states are not scored; no mAP, no independent field accuracy claim. Errors are retained.'}
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(groups, ensure_ascii=False))
    if any(r['job']['status'] != 'succeeded' for r in records):
        raise SystemExit('Technical failure in photographic evaluation; see evidence')

if __name__ == '__main__': main()
