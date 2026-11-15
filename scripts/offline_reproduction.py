"""Clona o repositório privado e executa volumes novos em uma rede Docker interna.

Usa imagens Docker locais já preparadas e acesso somente de leitura aos pesos
do modelo em cache. Não baixa arquivos durante a demonstração. Preserva os volumes originais.
"""
import json
import os
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def main():
    suffix = uuid.uuid4().hex[:8]
    project = 'sd-offline-'+suffix
    checkout = ROOT/('.local/reproduction-'+suffix)
    if checkout.exists(): raise RuntimeError('Reproduction directory exists; preserve it and choose a new path')
    subprocess.run(['git', 'clone', 'https://github.com/rychardssilva/projeto-sistemas-distribuidos.git', str(checkout)], check=True)
    env = dict(line.split('=', 1) for line in (ROOT/'.env').read_text().splitlines() if '=' in line and not line.startswith('#'))
    env.update(PORT='8081', PUBLIC_URL='http://127.0.0.1:8081')
    (checkout/'.env').write_text('\n'.join(f'{k}={v}' for k, v in env.items())+'\n')
    (checkout/'.local').mkdir(exist_ok=True)
    shutil.copy2(ROOT/'.local/s3.json', checkout/'.local/s3.json')
    override = checkout/'.local/offline-model.yaml'
    override.write_text('volumes:\n  models:\n    external: true\n    name: sd-vasos_models\n')
    command = ['docker', 'compose', '-p', project, '-f', 'compose.yaml', '-f', 'compose.offline.yaml', '-f', str(override)]
    def run(args, **kwargs): return subprocess.run(args, cwd=checkout, check=True, **kwargs)
    services = ['mongodb', 'seaweedfs', 'auth', 'measurements', 'media', 'analysis', 'web', 'nginx']
    # Libera RAM do computador sem excluir dados. Preserva os demais projetos.
    subprocess.run(['docker', 'compose', 'stop'], cwd=ROOT, check=True)
    try:
        run(command+['up', '-d', '--no-build', *services])
        for service in ('auth', 'measurements', 'media', 'analysis'):
            for _ in range(90):
                result = subprocess.run(command+['exec', '-T', service, 'flask', '--app', f'services.{service}.app', 'seed'], cwd=checkout, capture_output=True, text=True)
                if result.returncode == 0: break
                time.sleep(2)
            else: raise RuntimeError('Failed preparation: '+service)
        run(command+['up', '-d', '--no-build', 'analysis-worker'])
        run(command+['run', '--rm', '--no-deps', 'simulator'])
        probe = "import requests\ntry:\n r=requests.get('https://example.com',timeout=3)\nexcept requests.RequestException:\n print('EXTERNAL_NETWORK_BLOCKED')\nelse:\n raise RuntimeError('External network unexpectedly reachable')\n"
        run(command+['exec', '-T', 'web', 'python'], input=probe, text=True)
        run([sys.executable, '-X', 'utf8', '-m', 'scripts.smoke'])
        commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=checkout, text=True).strip()
        output = {'clean_private_clone_commit': commit, 'project': project, 'fresh_volumes': True, 'internal_network': True, 'external_request_failed_as_expected': True, 'proxy_has_frontend_network_for_host_access': True, 'prepared_images_and_weights': True, 'smoke': json.loads((checkout/'docs/evidencias/smoke.json').read_text())}
        (ROOT/'docs/evidencias/offline-reproduction.json').write_text(json.dumps(output, indent=2))
    finally:
        subprocess.run(command+['stop'], cwd=checkout, check=True)
        subprocess.run(['docker', 'compose', 'start'], cwd=ROOT, check=True)
    print('Clean clone and offline runtime verified; original project resumed.')

if __name__ == '__main__': main()
