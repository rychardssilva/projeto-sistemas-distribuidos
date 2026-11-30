"""Prepara e atualiza configurações locais, sem expor ou substituir credenciais existentes."""
import json
import secrets
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def storage_config(values):
    local = ROOT / '.local'
    local.mkdir(exist_ok=True)
    identities = []
    for name, prefix, actions in [('administracao', 'S3', ['Admin', 'Read', 'Write', 'List', 'Tagging']), ('leitura', 'S3_READ', ['Read:photos', 'List:photos']), ('escrita', 'S3_WRITE', ['Write:photos'])]:
        if prefix+'_ACCESS_KEY' in values and prefix+'_SECRET_KEY' in values:
            identities.append({'name': name, 'credentials': [{'accessKey': values[prefix+'_ACCESS_KEY'], 'secretKey': values[prefix+'_SECRET_KEY']}], 'actions': actions})
    if identities:
        (local / 's3.json').write_text(json.dumps({'identities': identities}), encoding='utf-8')
    config = local / 'influx.json'
    template = ROOT / 'infra/influx.example.json'
    if not config.exists() and template.exists():
        config.write_text(template.read_text(encoding='utf-8'), encoding='utf-8')
    elif config.is_file():
        settings = json.loads(config.read_text(encoding='utf-8'))
        for key, value in {'enabled': False, 'default_site': 'demonstracao', 'default_sensor': 'sensor-demonstracao', 'lookback_hours': 24, 'rssi_field': 'rssi', 'view': 'all'}.items():
            settings.setdefault(key, value)
        config.write_text(json.dumps(settings, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')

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
        if existing.get('MATCH_WINDOW_SECONDS') == '60':
            updated = updated.replace('MATCH_WINDOW_SECONDS=60\n', 'MATCH_WINDOW_SECONDS=600\n')
        if existing.get('PIPELINE_VERSION') in ('scene-yolo11n-ocr-v2', 'scene-yolov8n-ocr-v3', 'scene-yolov8n-target-ocr-v4', 'scene-yolov8n-target-ocr-v5', 'scene-yolov8n-target-ocr-v6', 'scene-yolov8n-priority-ocr-v7'):
            updated = updated.replace('PIPELINE_VERSION='+existing['PIPELINE_VERSION'], 'PIPELINE_VERSION=scene-yolov8n-enhanced-ocr-v8')
        missing = {key: value for key, value in values.items() if key not in existing}
        if missing:
            updated = updated.rstrip()+'\n'+''.join(f'{key}={value}\n' for key, value in missing.items())
        if updated != original:
            target.write_text(updated, encoding='utf-8')
        storage_config({**values, **existing})
        print('Configuração atualizada; credenciais existentes preservadas.')
        return
    local = ROOT / '.local'
    local.mkdir(exist_ok=True)
    storage_config(values)
    target.write_text('\n'.join(f'{k}={v}' for k, v in values.items()) + '\n', encoding='utf-8')
    (local / 'credentials.txt').write_text('Local demonstration only\noperador: ' + values['OPERATOR_PASSWORD'] + '\nleitor: ' + values['READER_PASSWORD'] + '\n', encoding='utf-8')
    print('Created .env, .local/s3.json and .local/credentials.txt (ignored by Git).')

if __name__ == '__main__':
    main()
