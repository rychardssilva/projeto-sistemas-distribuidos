"""Verifica pressão, local e correlação temporal pelas APIs autenticadas reais."""
from scripts.test_artifacts import clean_test_data
from scripts.support import evidence_dir, evidence_file
import json
import uuid
from pathlib import Path
import requests
from scripts.support import api_token
from scripts.support import config

@clean_test_data
def main():
    env = config()
    session = requests.Session()
    session.headers['Authorization'] = 'Bearer '+api_token(env)
    base = env['PUBLIC_URL']+'/api/medicoes'
    checks = []
    sites = session.get(base+'/sites', timeout=15)
    assert sites.status_code == 200 and any(s['site_id']=='estufa-01' for s in sites.json()['items'])
    body = dict(site_id='estufa-01', sensor_id='teste-bme280', captured_at='2026-11-16T15:00:00-03:00', temperature_c=25, humidity_pct=60, pressure_hpa=1013.25, source='simulated_scenario')
    for pressure in (300, 1013.25, 1100):
        headers = {'Idempotency-Key': str(uuid.uuid4())}
        response = session.post(base+'/readings', headers=headers, json={**body,'pressure_hpa':pressure},timeout=15)
        assert response.status_code==201, response.text
        assert response.json()['pressure_hpa']==pressure
        again=session.post(base+'/readings',headers=headers,json={**body,'pressure_hpa':pressure},timeout=15)
        assert again.json()['measurement_id']==response.json()['measurement_id']
        checks.append('pressao aceita e idempotente: '+str(pressure))
    for pressure in (299,1101,True,'1013',None):
        response=session.post(base+'/readings',headers={'Idempotency-Key':str(uuid.uuid4())},json={**body,'pressure_hpa':pressure},timeout=15)
        assert response.status_code==400, response.text
    missing={k:v for k,v in body.items() if k!='pressure_hpa'}
    assert session.post(base+'/readings',headers={'Idempotency-Key':str(uuid.uuid4())},json=missing,timeout=15).status_code==400
    match=session.get(base+'/nearest',params={'site_id':'estufa-01','captured_at':body['captured_at']},timeout=15)
    assert match.json()['measurement']['meta']['site_id']=='estufa-01'
    absent=session.get(base+'/nearest',params={'site_id':'outro-local','captured_at':body['captured_at']},timeout=15)
    assert absent.json()['measurement'] is None
    checks += ['pressao invalida rejeitada','pressao obrigatoria','associacao no mesmo local','outro local sem associacao']
    evidence_file('ambiente.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf-8')
    print('PASS: '+str(len(checks))+' verificacoes ambientais reais.')

if __name__=='__main__':main()
