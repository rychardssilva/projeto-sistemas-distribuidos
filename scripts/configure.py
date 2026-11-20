"""Prepara e atualiza configurações locais, sem expor ou substituir credenciais existentes."""
import json
import secrets
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def main():
    target = ROOT / '.env'
    text = (ROOT / '.env.example').read_text(encoding='utf-8')
    values = {}
    for line in text.splitlines():
        if '=' in line and not line.startswith('#'):
            key, value = line.split('=', 1)
            values[key] = secrets.token_hex(24) if value == 'generate-locally' else value
    if target.exists():
        original = target.read_text(encoding='utf-8')
        existing = dict(line.split('=', 1) for line in original.splitlines() if '=' in line and not line.startswith('#'))
        updated = original
        if existing.get('PIPELINE_VERSION') in ('scene-yolo11n-ocr-v2', 'scene-yolov8n-ocr-v3'):
            updated = updated.replace('PIPELINE_VERSION='+existing['PIPELINE_VERSION'], 'PIPELINE_VERSION=scene-yolov8n-target-ocr-v4')
        missing = {key: value for key, value in values.items() if key not in existing}
        if missing:
            updated = updated.rstrip()+'\n'+''.join(f'{key}={value}\n' for key, value in missing.items())
        if updated != original:
            target.write_text(updated, encoding='utf-8')
        print('Configuração atualizada; credenciais existentes preservadas.')
        return
    local = ROOT / '.local'
    local.mkdir(exist_ok=True)
    identity = {'identities': [{'name': 'media', 'credentials': [{'accessKey': values['S3_ACCESS_KEY'], 'secretKey': values['S3_SECRET_KEY']}], 'actions': ['Admin', 'Read', 'Write', 'List', 'Tagging']}]}
    (local / 's3.json').write_text(json.dumps(identity), encoding='utf-8')
    target.write_text('\n'.join(f'{k}={v}' for k, v in values.items()) + '\n', encoding='utf-8')
    (local / 'credentials.txt').write_text('Local demonstration only\noperador: ' + values['OPERATOR_PASSWORD'] + '\nleitor: ' + values['READER_PASSWORD'] + '\n', encoding='utf-8')
    print('Created .env, .local/s3.json and .local/credentials.txt (ignored by Git).')

if __name__ == '__main__':
    main()
