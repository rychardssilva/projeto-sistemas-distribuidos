import hashlib
import json
import os
from pathlib import Path
import requests

def main():
    path = Path(os.getenv('YOLO_MODEL', '/models/yolo11n.pt'))
    path.parent.mkdir(parents=True, exist_ok=True)
    url = 'https://github.com/ultralytics/assets/releases/download/v8.3.0/yolo11n.pt'
    if not path.exists():
        response = requests.get(url, timeout=120)
        response.raise_for_status()
        temporary = path.with_suffix('.download')
        temporary.write_bytes(response.content)
        temporary.replace(path)
    manifest = {'file': path.name, 'url': url, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(), 'bytes': path.stat().st_size}
    path.with_suffix('.json').write_text(json.dumps(manifest, indent=2))
    print(json.dumps(manifest))

if __name__ == '__main__': main()
