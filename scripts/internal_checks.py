"""Verificações administrativas de integração; cada serviço inspeciona apenas seu armazenamento."""
from scripts.support import evidence_dir, evidence_file
import json
import subprocess
from pathlib import Path

def execute(service, code):
    response = subprocess.run(['docker', 'compose', 'exec', '-T', service, 'python'], input=code, capture_output=True, text=True, check=True)
    return json.loads(response.stdout)

def main():
    media = execute('media', '''
import hashlib, json, requests
from services.media.app import storage
from common.http import database
s = storage()
d = database('media')
photo = d.images.find_one({'status': 'ready'})
response = requests.get('http://seaweedfs:8333/photos/'+photo['object_key'], timeout=10)
assert response.status_code == 403
objects = s.get_object(Bucket='photos', Key=photo['object_key'])['Body'].read()
assert hashlib.sha256(objects).hexdigest() == photo['sha256']
print(json.dumps({'anonymous_s3': response.status_code, 'hash_matches': True}))
''')
    measurements = execute('measurements', '''
import json
from common.http import database
d = database('measurements')
info = list(d.list_collections(filter={'name':'readings'}))[0]
assert info['options']['timeseries']['timeField'] == 'captured_at'
scenario = d.readings.count_documents({'meta.sensor_id': {'$regex': '^bme280-simulado-'}, 'pressure_hpa': {'$exists':True}})
assert scenario >= 10
ids = list(d.readings.aggregate([{'$group': {'_id':'$measurement_id','n':{'$sum':1}}},{'$match': {'n':{'$gt':1}}}]))
assert not ids
print(json.dumps({'time_series': True, 'scenario_count': scenario, 'duplicate_ids': len(ids)}))
''')
    output = {'media': media, 'measurements': measurements}
    evidence_file('internal.json').write_text(json.dumps(output, indent=2))
    print(json.dumps(output))

if __name__ == '__main__': main()
