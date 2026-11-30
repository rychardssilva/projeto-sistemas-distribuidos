"""Teste real de coleta: bucket isolado representa a VPS, sem alterar sua configuração."""
import json
import os
import subprocess
import sys
import tempfile
import uuid
from datetime import timedelta
from pathlib import Path
import requests
from common.domain import utcnow
from integrations.sensor_collector import collect_once
from services.measurements.store import InfluxStore


def main():
    store = InfluxStore()
    headers = {'Authorization':'Token '+store.token}
    orgs = requests.get(store.url+'/api/v2/orgs',headers=headers,params={'org':store.org},timeout=15).json()
    org_id = orgs['orgs'][0]['id']
    bucket = 'teste-vps-'+uuid.uuid4().hex
    response=requests.post(store.url+'/api/v2/buckets',headers=headers,json={'orgID':org_id,'name':bucket,'retentionRules':[]},timeout=15)
    response.raise_for_status(); bucket_id=response.json()['id']
    at=utcnow().replace(microsecond=0)
    capture=None
    destination_id=None
    authorization_id=None
    original_env=dict(os.environ)
    try:
        response=requests.post(store.url+'/api/v2/buckets',headers=headers,json={'orgID':org_id,'name':bucket+'-destino','retentionRules':[]},timeout=15)
        response.raise_for_status();destination_id=response.json()['id']
        store.bucket=bucket+'-destino'
        response=requests.post(store.url+'/api/v2/authorizations',headers=headers,json={'orgID':org_id,'description':'Ensaio temporário de leitura da VPS','permissions':[{'action':'read','resource':{'type':'buckets','id':bucket_id,'orgID':org_id}}]},timeout=15)
        response.raise_for_status();authorization=response.json();authorization_id=authorization['id']
        line='measurements temperature=25.0,humidity=60.0,pressure=101325.0,rssi=-62.0 '+str(int(at.timestamp()))
        response=requests.post(store.url+'/api/v2/write',headers=headers,params={'org':store.org,'bucket':bucket,'precision':'s'},data=line,timeout=15)
        response.raise_for_status()
        with tempfile.TemporaryDirectory() as folder:
            config={'enabled':True,'url':store.url,'org':store.org,'bucket':bucket,'measurement':'measurements','fields':{'temperature_c':'temperature','humidity_pct':'humidity','pressure_hpa':'pressure'},'pressure_unit':'Pa','tags':{'site':'site_id','sensor':'sensor_id'},'site_map':{},'default_site':'demonstracao','default_sensor':'sensor-demonstracao','rssi_field':'rssi','lookback_hours':1}
            path=Path(folder)/'config.json';path.write_text(json.dumps(config))
            os.environ.update(INFLUX_CONFIG=str(path),INFLUX_TOKEN=authorization['token'],INFLUX_TOKEN_FILE=str(Path(folder)/'missing'),COLLECTOR_STATE=str(Path(folder)/'state.json'),MEASUREMENTS_DB=str(Path(folder)/'control.sqlite'),LOCAL_INFLUX_BUCKET=store.bucket)
            denied=requests.post(store.url+'/api/v2/write',headers={'Authorization':'Token '+authorization['token']},params={'org':store.org,'bucket':bucket,'precision':'s'},data=line,timeout=15)
            assert denied.status_code in (401,403)
            before=store.readings(start=(at-timedelta(seconds=1)).isoformat(),end=(at+timedelta(seconds=1)).isoformat(),site='demonstracao')
            assert collect_once(store=store,now=at+timedelta(seconds=1))==1
            first=store.readings(start=at.isoformat(),end=at.isoformat(),site='demonstracao')
            row=next(row for row in first if row['measurement_id'] not in {row['measurement_id'] for row in before})
            capture=row['measurement_id']
            assert row['pressure_hpa']==1013.25 and row['rssi']==-62 and row['temperature_c']==25
            # Um novo processo usa o cursor salvo, como após reiniciar o coletor.
            command='from integrations.sensor_collector import collect_once;from common.domain import timestamp;assert collect_once(now=timestamp('+repr((at+timedelta(seconds=1)).isoformat())+'))==1'
            subprocess.run([sys.executable,'-c',command],check=True,capture_output=True)
            repeated=store.readings(measurement_id=capture)
            assert len(repeated)==1 and repeated[0]['received_at']==row['received_at']
            assert row['meta']=={'site_id':'demonstracao','sensor_id':'sensor-demonstracao'}
            isolated=InfluxStore();isolated.bucket=bucket
            isolated.write({**row,'measurement_id':'real-isolado'})
            isolated.write({**row,'measurement_id':'simulado-isolado','source':'simulated_scenario'})
            assert len(isolated.readings())==2
            isolated.clear()
            assert [item['measurement_id'] for item in isolated.readings()]==['real-isolado']
            remap={key:row[key] for key in ('captured_at','temperature_c','humidity_pct','pressure_hpa','source')}
            remap.update(capture_id='remapeamento-isolado',site_id='campo-a',sensor_id='sensor')
            assert isolated.upsert_collected(remap)
            original_receipt=isolated.readings(measurement_id='remapeamento-isolado')[0]['received_at']
            assert isolated.upsert_collected({**remap,'site_id':'campo-b'})
            changed=isolated.readings(measurement_id='remapeamento-isolado')
            assert len(changed)==1 and changed[0]['meta']['site_id']=='campo-b'
            assert changed[0]['received_at']==original_receipt
            print('PASS: consulta real Flux sem tags, copia local, conversao Pa/hPa, rssi, fim inclusivo e repeticao sem duplicar')
            print('PASS: limpeza de simulacoes preserva leituras reais em bucket isolado')
            print('PASS: remapeamento de local sem duplicar e primeiro recebimento preservado')
            print('PASS: novo processo retoma o cursor e token remoto nao permite escrita')
    finally:
        try:
            for identifier in (authorization_id,):
                if identifier: requests.delete(store.url+'/api/v2/authorizations/'+identifier,headers=headers,timeout=15).raise_for_status()
        finally:
            try:
                for identifier in (destination_id,bucket_id):
                    if identifier: requests.delete(store.url+'/api/v2/buckets/'+identifier,headers=headers,timeout=15).raise_for_status()
            finally:
                os.environ.clear();os.environ.update(original_env)


if __name__=='__main__': main()
