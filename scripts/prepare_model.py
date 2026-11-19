import hashlib
import json
import os
from pathlib import Path
import requests

EXPECTED_SHA256 = 'f59b3d833e2ff32e194b5bb8e08d211dc7c5bdf144b90d2c8412c47ccfc83b36'

def main():
    path = Path(os.getenv('YOLO_MODEL', '/models/yolov8n.pt'))
    path.parent.mkdir(parents=True, exist_ok=True)
    url = 'https://github.com/ultralytics/assets/releases/download/v8.3.0/yolov8n.pt'
    if not path.exists():
        response = requests.get(url, timeout=120)
        response.raise_for_status()
        if hashlib.sha256(response.content).hexdigest() != EXPECTED_SHA256:
            raise RuntimeError('O arquivo recebido não corresponde aos pesos YOLOv8n validados')
        temporary = path.with_suffix('.download')
        temporary.write_bytes(response.content)
        temporary.replace(path)
    manifest = {'file': path.name, 'url': url, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'bytes': path.stat().st_size}
    if manifest['sha256'] != EXPECTED_SHA256:
        raise RuntimeError('Hash dos pesos diferente da versão validada; confira a origem')
    path.with_suffix('.json').write_text(json.dumps(manifest, indent=2))
    print(json.dumps(manifest))

if __name__ == '__main__': main()
