"""Backup consistente com escritores parados. Restaure APENAS em um projeto Compose ainda não usado."""
from scripts.support import evidence_dir, evidence_file
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WRITERS = ['nginx', 'web', 'analysis-worker', 'analysis', 'media', 'measurements', 'auth', 'sensor-collector', 'drive-importer', 'sensor-entry', 'sensor-input', 'mqtt-sensor', 'alerts-worker']

def run(args, capture=False):
    return subprocess.run(args, cwd=ROOT, check=True, text=True, stdout=subprocess.PIPE if capture else None).stdout

def wait_influx(compose):
    for _ in range(60):
        result=subprocess.run(compose+['exec','-T','influxdb','influx','ping'],cwd=ROOT,capture_output=True)
        if result.returncode==0: return
        time.sleep(1)
    raise RuntimeError('InfluxDB não ficou pronto; confira os logs antes de continuar')

def counts(compose):
    result = {}
    for service in ('media', 'analysis'):
        program = "import json; from common.http import database; d=database('"+service+"'); print(json.dumps({n:d[n].count_documents({}) for n in d.list_collection_names() if not n.startswith('system.')}))"
        output = run(compose+['run', '--rm', '--no-deps', service, 'python', '-c', program], capture=True)
        result[service] = json.loads(output)
    program="import json; from services.measurements.store import InfluxStore; print(json.dumps({'readings':len(InfluxStore().readings())}))"
    result['measurements']=json.loads(run(compose+['run','--rm','--no-deps','measurements','python','-c',program],capture=True))
    return result

def validate_restore_config(folder):
    if (ROOT/'.env').read_bytes() != (folder/'private/.env').read_bytes():
        raise RuntimeError('Use a configuração do backup em uma cópia separada do projeto antes de restaurar')
    for name in ('s3.json','influx.json','influx-token','sensor.json','sensor-token','mqtt-password','sensor-influx-access.json'):
        saved=folder/'private'/name
        current=ROOT/'.local'/name
        if saved.is_file()!=current.is_file() or (saved.is_file() and current.read_bytes()!=saved.read_bytes()):
            raise RuntimeError('Restaure a configuração privada '+name+' do backup em uma cópia separada do projeto antes de continuar')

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
        active = run(compose+['ps','--services','--status','running'], capture=True).splitlines()
        writers = [name for name in WRITERS if name in active]
        if writers: run(compose+['stop']+writers)
        try:
            run(compose+['exec', '-T', 'mongodb', 'sh', '-c', 'mongodump --username root --password "$MONGO_INITDB_ROOT_PASSWORD" --authenticationDatabase admin --archive=/tmp/sd.archive'])
            run(compose+['cp', 'mongodb:/tmp/sd.archive', str(folder/'mongo.archive')])
            for service in ('auth', 'web', 'measurements'):
                (folder/service).mkdir()
                run(compose+['cp', service+':/data/.', str(folder/service)])
            # Copia os arquivos do InfluxDB com o processo parado para manter consistência.
            run(compose+['stop','influxdb'])
            try:
                for name,source in [('influx','/var/lib/influxdb2'),('influx-config','/etc/influxdb2')]:
                    (folder/name).mkdir()
                    run(compose+['cp','influxdb:'+source+'/.',str(folder/name)])
            finally:
                run(compose+['start','influxdb'])
                wait_influx(compose)
            run(compose+['run', '--rm', '--no-deps', '--user', 'root', '-v', str(folder)+':/backup', 'media', 'python', '-m', 'scripts.object_backup', 'export'])
            private = folder/'private'
            private.mkdir()
            shutil.copy2(ROOT/'.env', private/'.env')
            shutil.copy2(ROOT/'.local/s3.json', private/'s3.json')
            for name in ('influx.json','influx-token','sensor.json','sensor-token','mqtt-password','sensor-influx-access.json'):
                if (ROOT/'.local'/name).is_file(): shutil.copy2(ROOT/'.local'/name,private/name)
            (folder/'counts.json').write_text(json.dumps(counts(compose), indent=2))
            manifest = {str(p.relative_to(folder)): hashlib.sha256(p.read_bytes()).hexdigest() for p in folder.rglob('*') if p.is_file()}
            (folder/'manifest.json').write_text(json.dumps(manifest, indent=2))
            print('Backup stored locally: '+str(folder))
        finally:
            if writers: run(compose+['start']+writers)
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
        validate_restore_config(folder)
        compose += ['-p', args.project]
        if not (folder/'influx').is_dir(): raise RuntimeError('Este backup antigo não contém o InfluxDB local; use a versão correspondente do projeto para restaurá-lo')
        run(compose+['create','influxdb'])
        run(compose+['cp',str(folder/'influx')+'/.','influxdb:/var/lib/influxdb2'])
        run(compose+['cp',str(folder/'influx-config')+'/.','influxdb:/etc/influxdb2'])
        run(compose+['up','-d','influxdb'])
        wait_influx(compose)
        run(compose+['up', '-d', 'mongodb', 'seaweedfs'])
        for _ in range(60):
            try:
                run(compose+['exec', '-T', 'mongodb', 'sh', '-c', 'mongosh --quiet --username root --password "$MONGO_INITDB_ROOT_PASSWORD" --authenticationDatabase admin --eval "quit(db.getSiblingDB(\'analysis\').getUser(\'analysis\') ? 0 : 1)"'])
                time.sleep(4)
                break
            except subprocess.CalledProcessError: time.sleep(2)
        run(compose+['cp', str(folder/'mongo.archive'), 'mongodb:/tmp/sd.archive'])
        run(compose+['exec', '-T', 'mongodb', 'sh', '-c', 'mongorestore --username root --password "$MONGO_INITDB_ROOT_PASSWORD" --authenticationDatabase admin --archive=/tmp/sd.archive --nsInclude="measurements.*" --nsInclude="media.*" --nsInclude="analysis.*"'])
        for service in ('auth', 'web', 'measurements'):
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
