"""Faz backup dos dados atuais e verifica a restauração em novos volumes sem excluir os existentes."""
import json
import subprocess
import sys
import uuid
from pathlib import Path


def main():
    root = Path(__file__).resolve().parents[1]
    evidence = root/'docs/evidencias/revisao-ambiental'
    evidence.mkdir(parents=True, exist_ok=True)
    def run(args, name):
        result = subprocess.run(args, cwd=root, capture_output=True, text=True,
                                encoding='utf-8', errors='replace')
        log = '\n'.join(line.rstrip() for line in (result.stdout+result.stderr).splitlines()).rstrip()+'\n'
        (evidence/(name+'.txt')).write_text(log, encoding='utf-8')
        if result.returncode:
            raise RuntimeError(name+' failed; inspect saved evidence')
    before = set((root/'backups').glob('*'))
    run([sys.executable, '-X', 'utf8', '-m', 'scripts.backup', 'backup'], 'backup')
    created = set((root/'backups').glob('*')) - before
    assert len(created) == 1
    folder = created.pop()
    project = 'sd-restore-review-'+uuid.uuid4().hex[:8]
    try:
        # Libera RAM durante os testes em volumes isolados. Preserva os outros projetos.
        run(['docker', 'compose', 'stop'], 'original-stop')
        run([sys.executable, '-X', 'utf8', '-m', 'scripts.backup', 'restore',
             '--directory', str(folder), '--project', project], 'restore')
        report = json.loads((root/'docs/evidencias/restore.json').read_text())
        report['backup_directory'] = folder.name
        (evidence/'backup-restore.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
        print('PASS: backup restored into new volumes; counts and S3 hashes verified', flush=True)
    finally:
        try:
            run(['docker', 'compose', '-p', project, 'stop'], 'restore-stop')
        finally:
            run(['docker', 'compose', 'start'], 'original-start')


if __name__ == '__main__':
    main()
