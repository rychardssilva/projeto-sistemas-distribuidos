"""Remove somente medições reconhecidas e contas novas dos ensaios de integração."""
from datetime import datetime
from functools import wraps
import inspect
import hashlib
import json
import subprocess
import requests
from scripts.support import ROOT


def is_test_reading(row):
    if row.get('source') not in ('simulated', 'simulated_scenario'): return False
    sensor = row.get('meta', {}).get('sensor_id')
    at = datetime.fromisoformat(row['captured_at'].replace('Z', '+00:00'))
    if sensor in ('smoke', 'recovery-test', 'legacy-regression', 'edges'): return True
    if sensor == 'teste-bme280': return at.date().isoformat() == '2026-11-16'
    return sensor == 'bme280-simulado-01' and at.date().isoformat() == '2026-11-14'


def execute(service, program):
    result = subprocess.run(['docker', 'compose', 'exec', '-T', service, 'python', '-'], cwd=ROOT,
                            input=program.encode('utf-8'), capture_output=True)
    if result.returncode: raise RuntimeError('Não foi possível conferir/limpar os dados de teste em ' + service)
    return json.loads(result.stdout.decode('utf-8'))


def snapshot():
    readings = execute('measurements', 'import json\nfrom datetime import datetime\nfrom services.measurements.store import InfluxStore\n' + inspect.getsource(is_test_reading) + '\nprint(json.dumps({r["measurement_id"]:r for r in InfluxStore().readings() if is_test_reading(r)}))')
    users = execute('auth', '''import json,sqlite3
with sqlite3.connect('file:/data/auth.sqlite?mode=ro',uri=True) as db:
 print(json.dumps(dict(db.execute("SELECT id,username FROM users WHERE username LIKE 'teste.%'"))))
''')
    hashes=[hashlib.sha256(path.read_bytes()).hexdigest() for path in (ROOT/'tests/fixtures').glob('fixture-*.png')]
    photos=execute('media','import json\nfrom common.http import database\nrows=database("media").images.find({"source":"synthetic_fixture","status":{"$ne":"deleted"},"sha256":{"$in":'+repr(hashes)+'}},{"_id":0,"image_id":1,"sha256":1})\nprint(json.dumps({r["image_id"]:r for r in rows}))')
    return {'readings': readings, 'users': users, 'photos': photos}


def purge(before):
    current = snapshot()
    readings = [row for key, row in current['readings'].items() if key not in before['readings']]
    users = {key: name for key, name in current['users'].items() if key not in before['users']}
    photos=[key for key in current.get('photos',{}) if key not in before.get('photos',{})]
    if photos:
        from scripts.support import api_token, config
        env=config();headers={'Authorization':'Bearer '+api_token(env)}
        for image_id in photos:
            response=requests.delete(env['PUBLIC_URL']+'/api/midia/images/'+image_id,headers=headers,timeout=30)
            if response.status_code!=204:raise RuntimeError('Não foi possível remover a foto sintética do ensaio; tente novamente pelo programa.')
    removed_readings = execute('measurements', '''import json
from datetime import timedelta
from common.domain import timestamp
from services.measurements.store import InfluxStore,control_db
rows = ''' + repr(readings) + '''
s=InfluxStore()
for row in rows:
 at=timestamp(row['captured_at'])
 predicate='_measurement="readings" AND measurement_id='+json.dumps(row['measurement_id'])
 s.request('/api/v2/delete',params={'org':s.org,'bucket':s.bucket},json={'start':at.isoformat(),'stop':(at+timedelta(microseconds=1)).isoformat(),'predicate':predicate}).close()
 with control_db() as db:db.execute('DELETE FROM ingestions WHERE measurement_id=?',(row['measurement_id'],))
print(json.dumps(len(rows)))
''')
    removed_users = execute('auth', '''import json,sqlite3
from services.auth.mirror import DatabaseMirror
users = ''' + repr(users) + '''
with sqlite3.connect('/data/auth.sqlite',timeout=30) as db:
 db.execute('PRAGMA foreign_keys=ON')
 for user_id,name in users.items():db.execute('DELETE FROM users WHERE id=? AND username=?',(user_id,name))
if users:DatabaseMirror('/data/auth.sqlite','/espelho').refresh()
print(json.dumps(len(users)))
''')
    return {'removed_readings': removed_readings, 'removed_users': removed_users, 'removed_photos':len(photos)}


def clean_test_data(function):
    @wraps(function)
    def wrapped(*args, **kwargs):
        before = snapshot()
        try: return function(*args, **kwargs)
        finally:
            result = purge(before)
            print('Limpeza do ensaio: ' + str(result['removed_readings']) + ' medições, ' + str(result['removed_users']) + ' contas e ' + str(result.get('removed_photos',0)) + ' fotos temporárias removidas.', flush=True)
    return wrapped
