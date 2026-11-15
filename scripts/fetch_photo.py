"""Baixa uma fotografia CC0 documentada, sem alterações, para comprovar a inferência real."""
import hashlib
import json
from pathlib import Path
from urllib.parse import quote
import requests

def main():
    name = 'Plant_at_pot.jpg'
    key = hashlib.md5(name.encode()).hexdigest()
    url = f'https://upload.wikimedia.org/wikipedia/commons/{key[0]}/{key[:2]}/{quote(name)}'
    response = requests.get(url, headers={'User-Agent': 'SDVasosAcademicDemo/1.0 (local coursework)'}, timeout=60)
    response.raise_for_status()
    folder = Path('datasets/demo')
    target = folder/'real-plant-cc0.jpg'
    target.write_bytes(response.content)
    manifest = {'file': target.name, 'kind': 'authorized_photo', 'author': 'Iswaryadhamodharan2001', 'license': 'CC0-1.0', 'source': 'https://commons.wikimedia.org/wiki/File:Plant_at_pot.jpg', 'download_url': url, 'modifications': 'none', 'sha256': hashlib.sha256(response.content).hexdigest(), 'scenario_time': '2026-11-14T15:00:00-03:00', 'timestamp_note': 'Reused scenario, not original capture time', 'expected_vase_present': True, 'expected_label': None}
    (folder/'real-photo-manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    print('Downloaded unchanged CC0 photo; provenance and hash recorded.')

if __name__ == '__main__': main()
