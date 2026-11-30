"""Verifica cadastro, login e visual responsivo no navegador com uma conta de teste."""
from scripts.test_artifacts import clean_test_data
from scripts.support import evidence_dir, evidence_file
import json
import argparse
import secrets
import subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright
from scripts.support import config


@clean_test_data
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--role', choices=['operador', 'leitor'], default='leitor')
    role = parser.parse_args().role
    base = config()['PUBLIC_URL']
    folder = evidence_dir('cadastro-perfis') / role
    folder.mkdir(parents=True, exist_ok=True)
    username = 'teste.cadastro.'+secrets.token_hex(4)
    password = secrets.token_urlsafe(24)
    with sync_playwright() as p:
        browser = p.chromium.launch(channel='msedge', headless=True)
        page = browser.new_page(viewport={'width': 1365, 'height': 900})
        page.goto(base+'/login?profile=reader')
        page.get_by_label('Usuário').wait_for()
        page.screenshot(path=str(folder/'login-desktop.png'), full_page=True)
        page.get_by_role('link', name='Criar conta', exact=True).click()
        assert page.locator('select[name=role]').count() == 0
        page.screenshot(path=str(folder/'cadastro-desktop.png'), full_page=True)
        page.set_viewport_size({'width': 390, 'height': 844})
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.screenshot(path=str(folder/'cadastro-mobile.png'), full_page=True)
        page.get_by_label('Usuário', exact=True).fill(username)
        page.get_by_label('Senha', exact=True).fill(password)
        page.get_by_label('Confirmar senha', exact=True).fill(password+'x')
        page.get_by_role('button', name='Criar conta', exact=True).click()
        page.get_by_role('alert').filter(has_text='As senhas não coincidem').wait_for()
        assert page.locator('select[name=role]').count() == 0
        page.get_by_label('Senha', exact=True).fill(password)
        page.get_by_label('Confirmar senha', exact=True).fill(password)
        page.get_by_role('button', name='Criar conta', exact=True).click()
        page.get_by_role('status').filter(has_text='Conta criada').wait_for()
        if role == 'operador':
            subprocess.run(['docker','compose','exec','-T','auth','flask','--app','services.auth.app','set-role',username,'--role','operador'],check=True)
            page.goto(base+'/login')
        page.get_by_label('Usuário', exact=True).fill(username)
        page.get_by_label('Senha', exact=True).fill(password)
        page.get_by_role('button', name='Entrar', exact=True).click()
        page.get_by_role('button', name='Autorizar', exact=True).click()
        page.get_by_role('heading', name='O ambiente, em registros.').wait_for()
        page.goto(base+'/images')
        assert page.locator('input[type=file]').count() == (1 if role == 'operador' else 0)
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        browser.close()
    (folder/'browser.json').write_text(json.dumps({'cadastro': True, 'confirmacao_senha': True,
        'login_oauth_nova_conta': True, 'perfil': role, 'permissoes_conferidas': True,
        'mobile_sem_rolagem_horizontal': True, 'conta_teste_removida_ao_final': username}, indent=2), encoding='utf-8')
    print('PASS: cadastro, confirmação, login OAuth, permissões de '+role+' e visual móvel.')


if __name__ == '__main__':
    main()
