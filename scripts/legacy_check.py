"""Verifica associação de medições antigas sem reescrever os dados históricos."""
import json
import os
import subprocess
import uuid
from pathlib import Path
import requests
from scripts.evaluate import api_token
from scripts.smoke import config


def main():
    env=config()
    client=requests.Session()
    client.headers['Authorization']='Bearer '+api_token(env)
    site='legacy-test-'+uuid.uuid4().hex
    capture='capture-'+uuid.uuid4().hex
    mid=str(uuid.uuid4())
    program=f'''from common.http import database
from common.domain import timestamp, utcnow
import uuid
d=database('measurements')
base={{'captured_at':timestamp('2025-01-01T00:00:00Z'),'received_at':utcnow(),'temperature_c':25,'humidity_pct':60,'source':'simulated_scenario','capture_id':{capture!r}}}
d.readings.insert_many([
{{**base,'measurement_id':{mid!r},'meta':{{'vase_id':{site!r},'sensor_id':'legacy-regression'}}}},
{{**base,'measurement_id':str(uuid.uuid4()),'meta':{{'site_id':'outro-local','vase_id':{site!r},'sensor_id':'legacy-regression'}}}},
{{**base,'measurement_id':str(uuid.uuid4()),'meta':{{'vase_id':'outro-vaso','sensor_id':'legacy-regression'}}}}
])
'''
    subprocess.run(['docker','compose','exec','-T','measurements','python'],input=program,text=True,check=True)
    base=env['PUBLIC_URL']+'/api/medicoes'
    checks=[]
    for shared in (False,True):
        params={'site_id':site,'captured_at':'2025-01-01T00:00:00Z'}
        if shared:params['capture_id']=capture
        response=client.get(base+'/nearest',params=params,timeout=15)
        response.raise_for_status()
        found=response.json()['measurement']
        assert found and found['measurement_id']==mid and 'pressure_hpa' not in found
        checks.append('capture_id' if shared else 'tempo')
    listing=client.get(base+'/readings',params={'site_id':site},timeout=15)
    listing.raise_for_status()
    assert listing.json()['total']==1 and listing.json()['items'][0]['measurement_id']==mid
    checks.append('lista_sem_misturar_locais')
    folder=Path(os.getenv('SD_EVIDENCE_DIR','docs/evidencias/revisao-ambiental-03'))
    folder.mkdir(parents=True,exist_ok=True)
    (folder/'legacy.json').write_text(json.dumps({'checks':checks,'registro_legado':mid,'pressao_nao_inventada':True},indent=2),encoding='utf-8')
    print('PASS: legado associado por tempo e captura; locais isolados e pressão ausente preservada.')


if __name__=='__main__':main()
