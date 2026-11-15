"""Registra versões instaladas e metadados de licença sem expor variáveis de ambiente."""
import json
import subprocess
from pathlib import Path

def main():
    folder = Path('docs/evidencias')
    folder.mkdir(exist_ok=True)
    for service in ('auth', 'analysis-worker'):
        command = ['docker', 'compose', 'exec', '-T', service]
        resolved = subprocess.check_output(command+['python', '-m', 'pip', 'freeze'], text=True)
        (folder/f'{service}-freeze.txt').write_text(resolved, encoding='utf-8')
        code = "import importlib.metadata as m,json; print(json.dumps([{'name':d.metadata['Name'],'version':d.version,'license':d.metadata.get('License-Expression') or d.metadata.get('License'),'urls':d.metadata.get_all('Project-URL'),'classifiers':[c for c in d.metadata.get_all('Classifier',[]) if 'License' in c]} for d in m.distributions()],indent=2))"
        metadata = subprocess.check_output(command+['python', '-c', code], text=True)
        (folder/f'{service}-packages.json').write_text(metadata, encoding='utf-8')
    system = subprocess.check_output(['docker', 'compose', 'exec', '-T', 'analysis-worker', 'dpkg-query', '-W'], text=True)
    (folder/'worker-debian-packages.txt').write_text(system, encoding='utf-8')
    languages = subprocess.check_output(['docker', 'compose', 'exec', '-T', 'analysis-worker', 'tesseract', '--list-langs'], text=True)
    (folder/'tesseract-languages.txt').write_text(languages, encoding='utf-8')
    weights = subprocess.check_output(['docker', 'compose', 'exec', '-T', 'analysis-worker', 'cat', '/models/yolo11n.json'], text=True)
    (folder/'yolo11n.json').write_text(weights, encoding='utf-8')
    images = []
    for tag in ('python:3.12.10-slim-bookworm', 'mongo:8.0.16', 'chrislusf/seaweedfs:3.97', 'nginx:1.28.0-alpine'):
        result = subprocess.run(['docker', 'image', 'inspect', tag, '--format', '{{json .RepoDigests}}'], capture_output=True, text=True)
        images.append({'tag': tag, 'digests': json.loads(result.stdout) if result.returncode == 0 else [], 'inspect_success': result.returncode == 0})
    (folder/'docker-images.json').write_text(json.dumps(images, indent=2), encoding='utf-8')
    print('Inventories saved without configuration secrets.')

if __name__ == '__main__': main()
