"""Cria um bucket de entrada e uma credencial restrita à escrita nesse bucket."""
import json
import sys
from pathlib import Path
import requests
from services.measurements.store import InfluxStore


def provision(bucket_name='entrada-sensor', saved_path='/config/sensor-influx-access.json'):
    store = InfluxStore()
    session = requests.Session()
    session.headers['Authorization'] = 'Token ' + store.token
    def call(method, path, allow_missing=False, **kwargs):
        response = session.request(method, store.url + path, timeout=(5, 20), allow_redirects=False, **kwargs)
        try:
            if allow_missing and response.status_code == 404: return None
            response.raise_for_status()
            return response.json() if response.content else {}
        finally: response.close()
    try:
        organizations = call('GET', '/api/v2/orgs', params={'org': store.org})['orgs']
        org = next(item['id'] for item in organizations if item['name'] == store.org)
        name = bucket_name
        listing = call('GET', '/api/v2/buckets', allow_missing=True, params={'orgID': org, 'name': name})
        buckets = listing['buckets'] if listing else []
        bucket = next((item for item in buckets if item['name'] == name), None)
        if bucket is None: bucket = call('POST', '/api/v2/buckets', json={'orgID': org, 'name': name, 'retentionRules': []})
        # A credencial existente é reutilizada apenas quando já foi gravada em /config.
        saved = Path(saved_path)
        if saved.is_file():
            access = json.loads(saved.read_text(encoding='utf-8'))
            authorization = call('GET', '/api/v2/authorizations/' + access['authorization_id'], allow_missing=True)
            permissions = authorization['permissions'] if authorization else []
            if len(permissions) == 1 and permissions[0]['action'] == 'write' and permissions[0]['resource']['id'] == bucket['id'] and authorization.get('status') == 'active':
                return access
        authorization = call('POST', '/api/v2/authorizations', json={
            'orgID': org, 'description': 'Envio do sensor: somente escrita no bucket entrada-sensor',
            'permissions': [{'action': 'write', 'resource': {'type': 'buckets', 'id': bucket['id'], 'orgID': org}}],
        })
        return {'organization': store.org, 'bucket': name, 'bucket_id': bucket['id'], 'authorization_id': authorization['id'], 'token': authorization['token']}
    finally: session.close()


if __name__ == '__main__':
    try: print(json.dumps(provision()))
    except Exception:
        print('Não foi possível preparar o bucket de entrada. Confira o InfluxDB local e a credencial administrativa.', file=sys.stderr)
        raise SystemExit(1)
