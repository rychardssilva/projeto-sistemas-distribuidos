"""Prepara tokens privados para testar a coleção Bruno, sem exibi-los no terminal."""
from pathlib import Path
import requests
from scripts.support import config, api_token, ROOT


def main():
    env = config()
    response = requests.post(env['PUBLIC_URL']+'/auth/oauth/token', auth=('simulator', env['SIMULATOR_SECRET']), data={'grant_type': 'client_credentials', 'scope': 'measurements:write'}, timeout=10)
    response.raise_for_status()
    values = {'base_url': env['PUBLIC_URL'], 'operator_token': api_token(env), 'reader_token': api_token(env, 'leitor'), 'simulator_token': response.json()['access_token']}
    path = ROOT/'.local/bruno/local.bru'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('vars {\n'+''.join(f'  {key}: {value}\n' for key, value in values.items())+'}\n', encoding='utf-8')
    print('Ambiente privado criado em .local/bruno/local.bru. Os tokens duram 15 minutos.')


if __name__ == '__main__': main()
