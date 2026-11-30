"""Verifica intervalos distintos e repetição idempotente no simulador real."""
from scripts.test_artifacts import clean_test_data
from scripts.support import evidence_dir, evidence_file
import json
import os
import secrets
import subprocess
from pathlib import Path
import requests
from scripts.support import api_token
from scripts.support import config


@clean_test_data
def main():
    env=config()
    client=requests.Session()
    client.headers['Authorization']='Bearer '+api_token(env)
    def total():
        response=client.get(env['PUBLIC_URL']+'/api/medicoes/readings',params={'site_id':'estufa-01','limit':1},timeout=15)
        response.raise_for_status()
        return response.json()['total']
    before=total()
    seed=secrets.randbelow(2**31)
    folder=evidence_dir()
    folder.mkdir(parents=True,exist_ok=True)
    for number,interval in enumerate((10,20,20)):
        result=subprocess.run(['docker','compose','run','--rm','--no-deps','simulator','python','-m','simulator.run','--start','2026-11-14T15:00:00-03:00','--count','3','--seed',str(seed),'--interval',str(interval)],capture_output=True,text=True,encoding='utf-8',errors='replace')
        log='\n'.join(line.rstrip() for line in (result.stdout+result.stderr).splitlines())+'\n'
        (folder/f'simulador-{number+1}.txt').write_text(log,encoding='utf-8')
        assert result.returncode==0, 'Falha ao executar o simulador; consulte a evidência.'
        assert total()-before==(3 if number==0 else 6), 'Duplicação ou ausência de leituras.'
    (folder/'simulador.json').write_text(json.dumps({'intervalos':[10,20,20],'novas_leituras':6,'repeticao_sem_duplicacao':True,'sem_conflito_entre_intervalos':True},indent=2),encoding='utf-8')
    print('PASS: intervalos 10/20 segundos aceitos; repetição mantém seis novas leituras.')


if __name__=='__main__':main()
