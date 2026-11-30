"""Verifica cadastro real com uma conexão do espelho local mantida aberta."""
from scripts.test_artifacts import clean_test_data
from scripts.support import evidence_dir, evidence_file
import json
import secrets
import sqlite3
import subprocess
import time
from pathlib import Path
from contextlib import closing
import requests
from scripts.support import config, csrf


@clean_test_data
def main():
    env=config()
    folder=Path('.local/banco')
    name='teste.espelho.'+secrets.token_hex(4)
    password=secrets.token_urlsafe(24)
    session=requests.Session()
    with closing(sqlite3.connect('file:'+str((folder/'auth.sqlite').resolve()).replace('\\','/')+'?mode=ro',uri=True)) as viewer:
        viewer.execute('SELECT username FROM users').fetchall()
        response=session.get(env['PUBLIC_URL']+'/auth/register',timeout=15)
        response.raise_for_status()
        response=session.post(response.url,data={'csrf':csrf(response),'username':name,'password':password,'password_confirm':password,'role':'leitor'},allow_redirects=False,timeout=15)
        assert response.status_code==303, 'O cadastro de teste falhou.'
        for _ in range(20):
            if viewer.execute('SELECT count(*) FROM users WHERE username=?',(name,)).fetchone()[0]==1:break
            time.sleep(1)
        else:raise AssertionError('O visualizador aberto não recebeu o novo cadastro.')
        assert name in (folder/'usuarios.html').read_text(encoding='utf-8')
        local=viewer.execute('SELECT username,scope FROM users ORDER BY username').fetchall()
        program="import sqlite3,json; d=sqlite3.connect('file:/data/auth.sqlite?mode=ro',uri=True); print(json.dumps(d.execute('SELECT username,scope FROM users ORDER BY username').fetchall()))"
        primary=json.loads(subprocess.check_output(['docker','compose','exec','-T','auth','python','-c',program]))
        assert primary==[list(row) for row in local]
        assert viewer.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
    output=evidence_file('espelho-conexao-aberta.json')
    output.write_text(json.dumps({'cadastro_real':True,'conexao_aberta_atualizada':True,'usuarios_e_permissoes_iguais':True,'html_atualizado':True,'integridade_sqlite':'ok','quantidade':len(local),'conta_teste_preservada':name},indent=2),encoding='utf-8')
    print('PASS: cadastro no Docker visível na conexão local aberta e no HTML; bancos iguais.')


if __name__=='__main__':main()
