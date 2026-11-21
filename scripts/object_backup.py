"""Executa na imagem de mídia. Exporta e importa S3 com manifesto SHA256, sem exclusões."""
import hashlib
import json
import sys
from pathlib import Path
from services.media.app import storage

def main():
    mode = sys.argv[1]
    root = Path('/backup/objects')
    root.mkdir(exist_ok=True, parents=True)
    s3 = storage()
    if mode == 'export':
        objects = []
        for batch in s3.get_paginator('list_objects_v2').paginate(Bucket='photos'):
            for entry in batch.get('Contents', []):
                obj = s3.get_object(Bucket='photos', Key=entry['Key'])
                data = obj['Body'].read()
                filename = hashlib.sha256(entry['Key'].encode()).hexdigest()
                (root/filename).write_bytes(data)
                objects.append({'key': entry['Key'], 'file': filename, 'sha256': hashlib.sha256(data).hexdigest(), 'content_type': obj.get('ContentType', 'application/octet-stream')})
        (root/'manifest.json').write_text(json.dumps(objects, indent=2))
    elif mode == 'import':
        objects = json.loads((root/'manifest.json').read_text())
        for obj in objects:
            data = (root/obj['file']).read_bytes()
            assert hashlib.sha256(data).hexdigest() == obj['sha256'], 'Backup corrupted'
            storage('write').put_object(Bucket='photos', Key=obj['key'], Body=data, ContentType=obj['content_type'])
            restored = s3.get_object(Bucket='photos', Key=obj['key'])['Body'].read()
            assert hashlib.sha256(restored).hexdigest() == obj['sha256'], 'Restore hash mismatch'
    else: raise ValueError(mode)
    print(json.dumps({'mode': mode, 'objects': len(objects), 'hashes_verified': True}))

if __name__ == '__main__': main()
