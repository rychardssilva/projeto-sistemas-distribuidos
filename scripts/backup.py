"""Backup consistente com escritores parados. Restaure APENAS em um projeto Compose ainda não usado."""
from scripts.support import evidence_dir, evidence_file
import argparse
import hashlib
import json
import re
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WRITERS = ['nginx', 'web', 'analysis-worker', 'analysis', 'media', 'measurements', 'auth']

def run(args, capture=False):
    return subprocess.run(args, cwd=ROOT, check=True, text=True, stdout=subprocess.PIPE if capture else None).stdout

def counts(compose):
    result = {}
    for service in ('measurements', 'media', 'analysis'):
        program = "import json; from common.http import database; d=database('"+service+"'); print(json.dumps({n:d[n].count_documents({}) for n in d.list_collection_names() if not n.startswith('system.')}))"
        output = run(compose+['run', '--rm', '--no-deps', service, 'python', '-c', program], capture=True)
        result[service] = json.loads(output)
    return result

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=['backup', 'restore'])
    parser.add_argument('--directory')
    parser.add_argument('--project')
    args = parser.parse_args()
    compose = ['docker', 'compose']
    if args.mode == 'backup':
        folder = ROOT/'backups'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
        folder.mkdir(parents=True, exist_ok=False)
        run(compose+['stop']+WRITERS)
        try:
            run(compose+['exec', '-T', 'mongodb', 'sh', '-c', 'mongodump --username root --password "$MONGO_INITDB_ROOT_PASSWORD" --authenticationDatabase admin --archive=/tmp/sd.archive'])
            run(compose+['cp', 'mongodb:/tmp/sd.archive', str(folder/'mongo.archive')])
            for service in ('auth', 'web'):
                (folder/service).mkdir()
                run(compose+['cp', service+':/data/.', str(folder/service)])
            run(compose+['run', '--rm', '--no-deps', '--user', 'root', '-v', str(folder)+':/backup', 'media', 'python', '-m', 'scripts.object_backup', 'export'])
            private = folder/'private'
            private.mkdir()
            shutil.copy2(ROOT/'.env', private/'.env')
            shutil.copy2(ROOT/'.local/s3.json', private/'s3.json')
            (folder/'counts.json').write_text(json.dumps(counts(compose), indent=2))
            manifest = {str(p.relative_to(folder)): hashlib.sha256(p.read_bytes()).hexdigest() for p in folder.rglob('*') if p.is_file()}
            (folder/'manifest.json').write_text(json.dumps(manifest, indent=2))
            print('Backup stored locally: '+str(folder))
        finally:
            run(compose+['start']+WRITERS)
    else:
        if not args.directory or not args.project or not re.fullmatch(r'sd-restore-[a-z0-9-]+', args.project):
            parser.error('restore needs --directory and a new --project sd-restore-NAME')
        folder = Path(args.directory).resolve()
        manifest = json.loads((folder/'manifest.json').read_text())
        for filename, expected in manifest.items():
            path = (folder/filename).resolve()
            if not path.is_relative_to(folder): raise RuntimeError('Unsafe backup path')
            assert hashlib.sha256(path.read_bytes()).hexdigest() == expected, 'Corrupted backup: '+filename
        existing = run(['docker', 'volume', 'ls', '--format', '{{.Name}}'], capture=True).splitlines()
        if any(v.startswith(args.project+'_') for v in existing): raise RuntimeError('Restore project already has volumes; choose another name')
        # Confira a configuração local antes de iniciar: as credenciais devem corresponder ao backup.
        if (ROOT/'.env').read_bytes() != (folder/'private/.env').read_bytes(): raise RuntimeError('Use configuration from backup in a separate checkout before restore')
        compose += ['-p', args.project]
        run(compose+['up', '-d', 'mongodb', 'seaweedfs'])
        import time
        for _ in range(60):
            try:
                run(compose+['exec', '-T', 'mongodb', 'sh', '-c', 'mongosh --quiet --username root --password "$MONGO_INITDB_ROOT_PASSWORD" --authenticationDatabase admin --eval "quit(db.getSiblingDB(\'analysis\').getUser(\'analysis\') ? 0 : 1)"'])
                time.sleep(4)
                break
            except subprocess.CalledProcessError: time.sleep(2)
        run(compose+['cp', str(folder/'mongo.archive'), 'mongodb:/tmp/sd.archive'])
        run(compose+['exec', '-T', 'mongodb', 'sh', '-c', 'mongorestore --username root --password "$MONGO_INITDB_ROOT_PASSWORD" --authenticationDatabase admin --archive=/tmp/sd.archive --nsInclude="measurements.*" --nsInclude="media.*" --nsInclude="analysis.*"'])
        for service in ('auth', 'web'):
            program = "import shutil,pathlib; [shutil.copy2(p,pathlib.Path('/data')/p.name) for p in pathlib.Path('/backup/"+service+"').iterdir() if p.is_file()]"
            run(compose+['run', '--rm', '--no-deps', '--user', 'root', '-v', str(folder)+':/backup:ro', service, 'python', '-c', program])
            run(compose+['run', '--rm', '--no-deps', '--user', 'root', service, 'chown', '-R', '10001:10001', '/data'])
        for attempt in range(90):
            result = subprocess.run(compose+['run', '--rm', '--no-deps', 'media', 'flask', '--app', 'services.media.app', 'seed'], cwd=ROOT, capture_output=True, text=True)
            if result.returncode == 0: break
            time.sleep(2)
        else: raise RuntimeError('Restored S3 did not become ready; original volumes preserved')
        run(compose+['run', '--rm', '--no-deps', '--user', 'root', '-v', str(folder)+':/backup', 'media', 'python', '-m', 'scripts.object_backup', 'import'])
        expected_counts = json.loads((folder/'counts.json').read_text())
        actual_counts = counts(compose)
        assert actual_counts == expected_counts, f'Restored counts differ: {actual_counts}'
        evidence = {'project': args.project, 'counts_match': True, 'counts': actual_counts, 'objects_hash_verified': True, 'source_volumes_preserved': True}
        evidence_file('restore.json').write_text(json.dumps(evidence, indent=2))
        print('Restored to new volumes for '+args.project+'. Original project preserved. Configure a different PORT before starting restored nginx; prepare model volume separately.')

if __name__ == '__main__': main()
