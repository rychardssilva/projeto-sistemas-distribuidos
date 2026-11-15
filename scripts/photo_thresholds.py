"""Compara limiares de forma exploratória com os pesos YOLO instalados, sem novo treinamento."""
import json
import subprocess
import uuid
from pathlib import Path

def main():
    destination = '/tmp/sd-photo-evaluation-'+uuid.uuid4().hex[:8]
    subprocess.run(['docker', 'compose', 'cp', 'datasets/photos', 'analysis-worker:'+destination], check=True)
    program = '''
import hashlib, json
from pathlib import Path
from PIL import Image, ImageOps
from ultralytics import YOLO
folder = Path(DESTINATION)
model = YOLO('/models/yolo11n.pt')
rows = json.loads((folder/'manifest.json').read_text())
report = {'weights_sha256': hashlib.sha256(Path('/models/yolo11n.pt').read_bytes()).hexdigest(), 'thresholds': {}, 'note': 'Exploratory same-sample comparison, not independent calibration or mAP. Current production threshold remains 0.25.'}
for threshold in (0.1, 0.25, 0.4, 0.6):
    groups = {}
    details = []
    for row in rows:
        with Image.open(folder/row['file']) as opened:
            image = ImageOps.exif_transpose(opened).convert('RGB')
        result = model.predict(image, device='cpu', conf=threshold, verbose=False)[0]
        detections = [{'class': model.names[int(b.cls.item())], 'confidence': float(b.conf.item()), 'box': b.xyxy[0].tolist()} for b in result.boxes]
        found = any(d['class'] in ('vase', 'potted plant') for d in detections)
        group = groups.setdefault(row['kind'], {'TP':0,'TN':0,'FP':0,'FN':0,'excluded':0})
        expected = row['expected_target_present']
        if expected is None: group['excluded'] += 1
        else: group[('TP' if found else 'FN') if expected else ('FP' if found else 'TN')] += 1
        details.append({'file':row['file'], 'expected':expected, 'detected':found, 'detections':detections})
    report['thresholds'][str(threshold)] = {'groups':groups, 'details':details}
print(json.dumps(report))
'''.replace('DESTINATION', repr(destination))
    result = subprocess.run(['docker', 'compose', 'exec', '-T', 'analysis-worker', 'python'], input=program,
                            capture_output=True, text=True, encoding='utf-8', errors='replace', check=True)
    report = json.loads(result.stdout.strip().splitlines()[-1])
    Path('docs/evidencias/photo-thresholds.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    for threshold, value in report['thresholds'].items(): print(threshold, value['groups'])

if __name__ == '__main__': main()
