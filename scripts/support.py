"""Configuração e utilitários compartilhados pelos scripts de operação e verificação."""
import base64
import hashlib
import json
import os
import re
import secrets
from pathlib import Path
from urllib.parse import urlencode, urlsplit, parse_qs
import requests

ROOT=Path(__file__).resolve().parents[1]

def evidence_dir(name=''):
    path=Path(os.getenv('SD_EVIDENCE_DIR', str(ROOT/'.local/verificacoes')))/name
    path.mkdir(parents=True,exist_ok=True)
    return path

def evidence_file(name):
    return evidence_dir()/name

def config():
    return dict(line.split('=', 1) for line in (ROOT/'.env').read_text().splitlines() if '=' in line and not line.startswith('#'))

def csrf(response):
    match = re.search(r'name="csrf" value="([^"]+)"', response.text)
    assert match, f'CSRF form missing, status {response.status_code}'
    return match.group(1)

def api_token(env, profile='operador'):
    base = env['PUBLIC_URL']
    browser = requests.Session()
    verifier = secrets.token_urlsafe(48)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=')
    scope = 'measurements:read media:read analysis:read'
    if profile == 'operador': scope += ' measurements:write media:write analysis:write'
    elif profile != 'leitor': raise ValueError('Perfil inválido')
    url = base+'/auth/oauth/authorize?'+urlencode({'response_type': 'code', 'client_id': 'web', 'redirect_uri': base+'/callback', 'scope': scope, 'state': 'evaluation', 'code_challenge': challenge, 'code_challenge_method': 'S256'})
    page = browser.get(url, timeout=10)
    page = browser.post(page.url, data={'csrf': csrf(page), 'username': profile, 'password': env['OPERATOR_PASSWORD' if profile == 'operador' else 'READER_PASSWORD']}, timeout=10)
    response = browser.post(page.url, data={'csrf': csrf(page), 'approve': 'yes'}, allow_redirects=False, timeout=10)
    code = parse_qs(urlsplit(response.headers['Location']).query)['code'][0]
    result = browser.post(base+'/auth/oauth/token', auth=('web', env['WEB_CLIENT_SECRET']), data={'grant_type': 'authorization_code', 'code': code, 'redirect_uri': base+'/callback', 'code_verifier': verifier}, timeout=10)
    result.raise_for_status()
    return result.json()['access_token']
