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
    measurements = execute('measurements', """
import json
from services.measurements.store import InfluxStore
rows=InfluxStore().readings()
ids=[row['measurement_id'] for row in rows]
assert len(ids)==len(set(ids))
scenario=sum(row['meta']['sensor_id'].startswith('bme280-simulado-') for row in rows)
assert scenario>=10
print(json.dumps({'time_series':'InfluxDB 2 OSS','scenario_count':scenario,'duplicate_ids':0}))
""")
    output = {'media': media, 'measurements': measurements}
    evidence_file('internal.json').write_text(json.dumps(output, indent=2))
    print(json.dumps(output))

if __name__ == '__main__': main()
