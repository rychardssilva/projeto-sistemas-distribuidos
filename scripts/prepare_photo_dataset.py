"""Obtém fotos licenciadas do Wikimedia, preservando os bytes e os metadados de atribuição."""
import hashlib
import html
import json
import re
from datetime import datetime, timezone
from pathlib import Path
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from services.media.app import validate_image

SOURCES = [
    ('Plant at pot.jpg', True), ('Flower pot*.jpg', True),
    ('Flower Vase.jpg', True), ('Glass Vase (49320596312).jpg', True),
    ('Flower Pot.jpg', True), ('Potted plants or snake plants.jpg', True),
    ('Potted Plant 2023.jpg', True), ('Flower Pot MET DP251432.jpg', True),
    ('Interior of a plant.jpg', False), ('Plante 2.JPG', False),
    ('Natural Landscape 2026.jpg', False), ('Landscape-3773899 1280.jpg', False),
]

def main():
    folder = Path('datasets/photos')
    folder.mkdir(parents=True, exist_ok=True)
    session = requests.Session()
    session.mount('https://', HTTPAdapter(max_retries=Retry(total=4, backoff_factor=2, status_forcelist=[429, 502, 503, 504])))
    session.headers['User-Agent'] = 'SDVasosAcademicDemo/1.0 (educational image evaluation)'
    records = []
    previous = json.loads((folder/'manifest.json').read_text(encoding='utf-8')) if (folder/'manifest.json').exists() else []
    for index, (title, present) in enumerate(SOURCES, 1):
        cached = next((r for r in previous if r['title'] == title), None)
        if cached and (folder/cached['file']).is_file():
            if hashlib.sha256((folder/cached['file']).read_bytes()).hexdigest() != cached['sha256']:
                raise RuntimeError('Cached image hash mismatch')
            records.append(cached)
            continue
        response = session.get('https://commons.wikimedia.org/w/api.php', params={
            'action': 'query', 'format': 'json', 'titles': 'File:'+title,
            'prop': 'imageinfo', 'iiprop': 'url|extmetadata|size|sha1', 'iiurlwidth': 1280}, timeout=60)
        response.raise_for_status()
        info = next(iter(response.json()['query']['pages'].values()))['imageinfo'][0]
        metadata = info['extmetadata']
        def field(key):
            return html.unescape(re.sub('<[^>]*>', '', str(metadata.get(key, {}).get('value', ''))))
        license_name = field('LicenseShortName')
        if license_name not in ('CC0', 'CC BY-SA 4.0'):
            raise RuntimeError('Review license before downloading: '+title+' '+license_name)
        url = info.get('thumburl', info['url'])
        result = session.get(url, timeout=90)
        result.raise_for_status()
        validate_image(result.content)
        filename = f'photo-{index:02d}.jpg'
        target = folder/filename
        if target.exists() and target.read_bytes() != result.content:
            raise RuntimeError('Existing source changed; preserve and review '+filename)
        target.write_bytes(result.content)
        record = {'file': filename, 'title': title, 'kind': 'authorized_photo',
                  'author': field('Artist'), 'license': license_name, 'license_url': field('LicenseUrl'),
                  'source_url': info['descriptionurl'], 'download_url': url,
                  'retrieved_at_utc': datetime.now(timezone.utc).isoformat(),
                  'modifications': 'Wikimedia thumbnail when supplied; no local pixel edits',
                  'sha256': hashlib.sha256(result.content).hexdigest(),
                  'vase_id': '01', 'captured_at': '2026-11-14T15:00:00-03:00',
                  'source': 'reused_demo', 'time_note': 'Scenario clock; not actual capture time',
                  'expected_target_present': present, 'expected_labels': [], 'expected_state': 'ilegível',
                  'label_note': 'No physical VASO label; unreadable state means no matching label pattern',
                  'annotation_status': 'pending_visual_review'}
        records.append(record)
        (folder/'manifest.json').write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding='utf-8')
        print(filename, license_name, len(result.content), title, flush=True)
    print('Downloaded 12 licensed photographs; visual annotation review required.')

if __name__ == '__main__': main()
