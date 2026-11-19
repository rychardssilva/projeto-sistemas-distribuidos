"""Verifica se o conteúdo versionado contém segredos gerados ou artefatos proibidos."""
import re
import subprocess
from pathlib import Path

def main():
    root = Path(__file__).resolve().parents[1]
    names = subprocess.check_output(['git', '-c', 'safe.directory='+str(root), 'ls-files', '-z'], cwd=root).decode('utf-8').split('\0')
    config = dict(line.split('=', 1) for line in (root/'.env').read_text().splitlines() if '=' in line and not line.startswith('#'))
    secrets = [value.encode() for value in config.values() if re.fullmatch('[a-f0-9]{48}', value)]
    if config.get('INFLUX_TOKEN'):
        secrets.append(config['INFLUX_TOKEN'].encode())
    violations = []
    for name in filter(None, names):
        path = root/name
        if name == '.env' or name.startswith(('.local/', '.venv/', 'backups/')) or path.suffix in ('.pt', '.sqlite', '.db'):
            violations.append(name+': forbidden artifact')
        data = subprocess.check_output(['git', '-c', 'safe.directory='+str(root), 'show', ':'+name], cwd=root)
        if any(secret in data for secret in secrets): violations.append(name+': generated secret found')
        if len(data) > 10*1024*1024: violations.append(name+': file exceeds 10 MiB review threshold')
    if violations: raise RuntimeError('\n'.join(violations))
    print(f'PASS: {len(list(filter(None,names)))} tracked files; no generated secrets, runtime data or large weights.')

if __name__ == '__main__': main()
