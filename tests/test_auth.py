import base64
import hashlib
import re
import sqlite3
from urllib.parse import parse_qs, urlencode, urlsplit
import pytest
from services.auth.app import create_app, ALL, READ
from werkzeug.security import check_password_hash

@pytest.fixture
def auth(tmp_path, monkeypatch):
    monkeypatch.setenv('AUTHLIB_INSECURE_TRANSPORT', '1')
    for name in ['AUTH_SECRET', 'WEB_CLIENT_SECRET', 'SIMULATOR_SECRET', 'COLLECTOR_SECRET', 'DRIVE_IMPORTER_SECRET', 'WORKER_SECRET', 'MEASUREMENTS_SECRET', 'MEDIA_SECRET', 'ANALYSIS_SECRET', 'OPERATOR_PASSWORD', 'READER_PASSWORD']:
        monkeypatch.setenv(name, 'test-only-secret')
    app = create_app({'TESTING': True, 'SECRET_KEY': 'test', 'DB_PATH': str(tmp_path/'auth.sqlite')})
    app.seed()
    return app, app.test_client()

def csrf(response): return re.search(r'name="csrf" value="([^"]+)"', response.text).group(1)


def register(client, username='nova.conta', **changes):
    fields = {'csrf': csrf(client.get('/register')), 'username': username,
              'password': 'test-only-secret', 'password_confirm': 'test-only-secret', 'role': 'leitor'}
    fields.update(changes)
    return client.post('/register', data=fields)


def test_registration_persists_hash_and_reader_permissions(auth):
    app, client = auth
    response = register(client, ' Nova.Conta ', scope='media:write', role='leitor')
    assert response.status_code == 303
    assert response.location == '/login?profile=reader'
    with sqlite3.connect(app.config['DB_PATH']) as db:
        name, password, scope = db.execute('SELECT username,password,scope FROM users WHERE username=?', ('nova.conta',)).fetchone()
    assert check_password_hash(password, 'test-only-secret')
    assert password != 'test-only-secret' and ':write' not in scope
    response, verifier = code(client, user=name)
    assert exchange(client, response, verifier).status_code == 200
    response, _ = code(client, user=name, scope='media:write')
    assert response.status_code == 403


def test_registration_operator_requires_internal_promotion(auth):
    app, client = auth
    assert register(client, role='operador').status_code == 403
    assert register(client).status_code == 303
    response, verifier = code(client, user='nova.conta', scope='media:write')
    assert response.status_code == 403
    result = app.test_cli_runner().invoke(args=['set-role', 'nova.conta', '--role', 'operador'])
    assert result.exit_code == 0
    response, verifier = code(client, user='nova.conta', scope='media:write analysis:write')
    token = exchange(client, response, verifier)
    assert token.status_code == 200
    assert set(token.json['scope'].split()) == {'media:write', 'analysis:write'}
    result = app.test_cli_runner().invoke(args=['set-role', 'nova.conta', '--role', 'leitor'])
    assert result.exit_code == 0
    info = client.post('/oauth/introspect', auth=('media', 'test-only-secret'), data={'token': token.json['access_token']})
    assert not info.json['active']


@pytest.mark.parametrize('changes', [
    {'username': 'a'}, {'username': '<script>'}, {'username': 'a'*33},
    {'password': 'curta'}, {'password': 'x'*129}, {'password_confirm': 'diferente'},
    {'role': 'admin'}, {'role': ''},
])
def test_registration_validation(auth, changes):
    app, client = auth
    assert register(client, **changes).status_code == (403 if 'role' in changes else 400)
    with sqlite3.connect(app.config['DB_PATH']) as db:
        assert db.execute('SELECT count(*) FROM users').fetchone()[0] == 2


def test_registration_duplicate_and_csrf(auth):
    app, client = auth
    assert client.post('/register', data={'username': 'sem.csrf'}).status_code == 400
    assert register(client).status_code == 303
    assert register(client, 'NOVA.CONTA').status_code == 409
    assert register(client, 'operador').status_code == 409
    with sqlite3.connect(app.config['DB_PATH']) as db:
        assert db.execute('SELECT count(*) FROM users').fetchone()[0] == 3


def test_registration_rate_limit(auth):
    _, client = auth
    for _ in range(5):
        assert register(client, 'x').status_code == 400
    response = register(client)
    assert response.status_code == 429
    assert 'Aguarde um minuto' in response.text


def test_registration_concurrent_duplicate(auth):
    app, _ = auth
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: register(app.test_client()).status_code, range(2)))
    assert sorted(results) == [303, 409]

def code(client, user='operador', scope='measurements:read', **changes):
    verifier = 'a'*48
    args = {'client_id': 'web', 'response_type': 'code', 'redirect_uri': 'http://127.0.0.1:8080/callback', 'scope': scope, 'state': 'test-state', 'code_challenge_method': 'S256', 'code_challenge': base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=')}
    args.update(changes)
    url = '/oauth/authorize?'+urlencode(args)
    client.get(url)
    response = client.get('/login')
    client.post('/login', data={'csrf': csrf(response), 'username': user, 'password': 'test-only-secret'})
    response = client.get(url)
    if response.status_code != 200: return response, verifier
    response = client.post(url, data={'csrf': csrf(response), 'approve': 'yes'})
    return response, verifier

def exchange(client, response, verifier):
    value = parse_qs(urlsplit(response.location).query)['code'][0]
    return client.post('/oauth/token', auth=('web', 'test-only-secret'), data={'grant_type': 'authorization_code', 'code': value, 'redirect_uri': 'http://127.0.0.1:8080/callback', 'code_verifier': verifier})


def test_default_web_login_adapts_to_reader_without_granting_writes(auth):
    _,client=auth
    response,verifier=code(client,user='leitor',scope=ALL,access_mode='account')
    assert response.status_code==302
    query=parse_qs(urlsplit(response.location).query)
    assert set(query['scope'][0].split())==set(READ.split())
    assert query['state']==['test-state'] and query['code_challenge_method']==['S256']
    # O prefixo /auth é aplicado pelo proxy em produção.
    path='/oauth/authorize?'+urlsplit(response.location).query
    consent=client.get(path)
    assert consent.status_code==200
    authorized=client.post(path,data={'csrf':csrf(consent),'approve':'yes'})
    token=exchange(client,authorized,verifier)
    assert token.status_code==200 and set(token.json['scope'].split())==set(READ.split())
    forged_args={key:values[0] for key,values in query.items()}
    forged_args.update(scope=ALL,access_mode='account')
    forged=client.post('/oauth/authorize?'+urlencode(forged_args),data={'csrf':csrf(consent),'approve':'yes'})
    assert forged.status_code==403 and 'application/json' not in forged.content_type
    assert 'Continuar com acesso de leitura' in forged.text


def authorized_header(client, username='operador', scope=ALL):
    response, verifier = code(client, user=username, scope=scope)
    token = exchange(client, response, verifier).json['access_token']
    return {'Authorization': 'Bearer '+token}, token


def test_user_administration_requires_full_operator_human_token(auth):
    _, client = auth
    assert client.get('/users').status_code == 401
    reader, _ = authorized_header(client, 'leitor', READ)
    assert client.get('/users', headers=reader).status_code == 403
    restricted, _ = authorized_header(client, scope=READ)
    assert client.get('/users', headers=restricted).status_code == 403
    operator, _ = authorized_header(client)
    response = client.get('/users', headers=operator)
    assert response.status_code == 200 and response.json['total'] == 2
    assert {row['role'] for row in response.json['items']} == {'leitor', 'operador'}
    assert all(set(row) == {'id', 'username', 'role', 'is_current'} for row in response.json['items'])
    assert 'password' not in response.text and 'tokens' not in response.text
    application = client.post('/oauth/token', auth=('drive-importer', 'test-only-secret'), data={'grant_type':'client_credentials', 'scope':ALL}).json['access_token']
    assert client.get('/users', headers={'Authorization':'Bearer '+application}).status_code == 403


def test_operator_can_promote_demote_and_revoke_target_tokens_and_codes(auth):
    app, client = auth
    target = app.test_client()
    assert register(target, 'conta.perfil').status_code == 303
    reader, old_token = authorized_header(target, 'conta.perfil', READ)
    pending, verifier = code(target, user='conta.perfil', scope=READ)
    operator, _ = authorized_header(client)
    rows = client.get('/users', headers=operator).json['items']
    identity = next(row['id'] for row in rows if row['username'] == 'conta.perfil')
    with sqlite3.connect(app.config['DB_PATH']) as db:
        original_password = db.execute('SELECT password FROM users WHERE id=?',(identity,)).fetchone()[0]
    result = client.post('/users/'+identity+'/role', headers=operator, json={'role':'operador'})
    assert result.status_code == 200 and result.json['changed'] and result.json['id'] == identity
    assert not client.post('/oauth/introspect', auth=('measurements','test-only-secret'), data={'token':old_token}).json['active']
    assert exchange(target, pending, verifier).status_code == 400
    promoted, promoted_token = authorized_header(target, 'conta.perfil', ALL)
    assert target.get('/users', headers=promoted).status_code == 200
    assert client.post('/users/'+identity+'/role', headers=operator, json={'role':'leitor'}).status_code == 200
    assert target.get('/users', headers=promoted).status_code == 401
    reader, reader_token = authorized_header(target, 'conta.perfil', READ)
    assert target.get('/users', headers=reader).status_code == 403
    assert not client.post('/users/'+identity+'/role', headers=operator, json={'role':'leitor'}).json['changed']
    assert client.post('/oauth/introspect', auth=('measurements','test-only-secret'), data={'token':reader_token}).json['active']
    with sqlite3.connect(app.config['DB_PATH']) as db:
        password, scope = db.execute('SELECT password,scope FROM users WHERE id=?',(identity,)).fetchone()
    assert password == original_password and scope == READ


def test_operator_cannot_demote_self_or_accept_arbitrary_permissions(auth):
    _, client = auth
    operator, _ = authorized_header(client)
    rows = client.get('/users', headers=operator).json['items']
    current = next(row['id'] for row in rows if row['is_current'])
    other = next(row['id'] for row in rows if not row['is_current'])
    assert client.post('/users/'+current+'/role', headers=operator, json={'role':'leitor'}).status_code == 409
    for body in ({'role':'admin'}, {'role':'operador','scope':'admin:all'}, [], {}):
        assert client.post('/users/'+other+'/role', headers=operator, json=body).status_code == 400
    assert client.post('/users/missing/role', headers=operator, json={'role':'operador'}).status_code == 404
    assert client.get('/users', headers=operator).status_code == 200

def test_pkce_and_reuse(auth):
    app, client = auth
    response, verifier = code(client)
    assert response.status_code == 302, response.text
    token = exchange(client, response, verifier)
    assert token.status_code == 200, token.text
    assert exchange(client, response, verifier).status_code == 400
    value = token.json['access_token']
    info = client.post('/oauth/introspect', auth=('measurements', 'test-only-secret'), data={'token': value})
    assert info.json['active'] and info.json['principal_type'] == 'user'
    client.post('/oauth/revoke', auth=('web', 'test-only-secret'), data={'token': value})
    assert not client.post('/oauth/introspect', auth=('measurements', 'test-only-secret'), data={'token': value}).json['active']


def test_jwt_has_signed_identity_role_and_fifteen_minute_lifetime(auth):
    import json
    app, client = auth
    response, verifier = code(client)
    token = exchange(client, response, verifier).json['access_token']
    parts = token.split('.')
    assert len(parts) == 3
    claims = json.loads(base64.urlsafe_b64decode(parts[1]+'='*(-len(parts[1])%4)))
    assert claims['exp']-claims['iat'] == 900
    assert claims['aud'] == 'observatorio-api' and claims['iss'].endswith('/auth')
    assert claims['role'] == 'administrador'
    with sqlite3.connect(app.config['DB_PATH']) as db:
        assert claims['sub'] == db.execute('SELECT id FROM users WHERE username="operador"').fetchone()[0]
    claims['scope'] = 'admin:all'
    parts[1] = base64.urlsafe_b64encode(json.dumps(claims).encode()).decode().rstrip('=')
    forged = '.'.join(parts)
    assert not client.post('/oauth/introspect', auth=('measurements', 'test-only-secret'), data={'token': forged}).json['active']
    parts[0] = base64.urlsafe_b64encode(b'{"alg":"none","typ":"at+jwt"}').decode().rstrip('=')
    assert not client.post('/oauth/introspect', auth=('measurements', 'test-only-secret'), data={'token': '.'.join(parts)}).json['active']


def test_old_public_operators_are_demoted_once_and_internal_grants_persist(auth):
    app, client = auth
    assert register(client, 'conta.antiga').status_code == 303
    path = app.config['DB_PATH']
    with sqlite3.connect(path) as db:
        db.execute('UPDATE users SET scope=? WHERE username="conta.antiga"', ('media:read media:write',))
        db.execute('DELETE FROM settings WHERE key="restricted_registration"')
    migrated = create_app({'TESTING': True, 'SECRET_KEY': 'test', 'DB_PATH': path})
    with sqlite3.connect(path) as db:
        assert ':write' not in db.execute('SELECT scope FROM users WHERE username="conta.antiga"').fetchone()[0]
        assert ':write' in db.execute('SELECT scope FROM users WHERE username="operador"').fetchone()[0]
    assert migrated.test_cli_runner().invoke(args=['set-role', 'conta.antiga', '--role', 'operador']).exit_code == 0
    create_app({'TESTING': True, 'SECRET_KEY': 'test', 'DB_PATH': path})
    with sqlite3.connect(path) as db:
        assert ':write' in db.execute('SELECT scope FROM users WHERE username="conta.antiga"').fetchone()[0]

def test_bad_pkce_and_redirect(auth):
    _, client = auth
    response, verifier = code(client)
    assert exchange(client, response, 'b'*48).status_code == 400
    response, _ = code(client, redirect_uri='https://invalid.example/callback')
    assert response.status_code == 400

def test_machine_and_reader(auth):
    _, client = auth
    result = client.post('/oauth/token', auth=('simulator', 'test-only-secret'), data={'grant_type': 'client_credentials', 'scope': 'measurements:write'})
    assert result.status_code == 200, result.text
    info = client.post('/oauth/introspect', auth=('media', 'test-only-secret'), data={'token': result.json['access_token']}).json
    assert info['resources'] == ['measurements'] and info['principal_type'] == 'client'
    response, _ = code(client, user='leitor', scope='media:write')
    assert response.status_code == 403


def test_retired_influx_collector_cannot_obtain_tokens(auth):
    _, client = auth
    result = client.post('/oauth/token', auth=('collector', 'test-only-secret'), data={'grant_type': 'client_credentials', 'scope': 'measurements:write media:write'})
    assert result.status_code == 401

def test_expiry_and_csrf(auth):
    app, client = auth
    assert client.post('/login', data={}).status_code == 400
    response, verifier = code(client)
    with sqlite3.connect(app.config['DB_PATH']) as db: db.execute('UPDATE codes SET created=0')
    assert exchange(client, response, verifier).status_code == 400

def test_wrong_password_and_token_expiry(auth):
    app, client = auth
    page = client.get('/login')
    bad = client.post('/login', data={'csrf': csrf(page), 'username': 'operador', 'password': 'wrong'})
    assert 'Usuário ou senha inválidos' in bad.text
    response, verifier = code(client)
    token = exchange(client, response, verifier).json['access_token']
    with sqlite3.connect(app.config['DB_PATH']) as db: db.execute('UPDATE tokens SET expires=0')
    assert not client.post('/oauth/introspect', auth=('measurements', 'test-only-secret'), data={'token': token}).json['active']

def test_login_rate_limit_and_unsupported_grant(auth):
    _, client = auth
    token = csrf(client.get('/login'))
    for _ in range(10):
        assert client.post('/login', data={'csrf': token, 'username': 'operador', 'password': 'wrong'}).status_code == 200
    assert client.post('/login', data={'csrf': token, 'username': 'operador', 'password': 'wrong'}).status_code == 429
    result = client.post('/oauth/token', auth=('web', 'test-only-secret'), data={'grant_type': 'password', 'username': 'operador', 'password': 'test-only-secret'})
    assert result.status_code == 400 and result.json['error'] == 'unsupported_grant_type'

def test_plain_pkce_rejected(auth):
    _, client = auth
    response, _ = code(client, code_challenge_method='plain')
    assert response.status_code == 400

def test_service_token_cannot_gain_other_scopes(auth):
    _, client = auth
    response = client.post('/oauth/token', auth=('simulator', 'test-only-secret'),
                           data={'grant_type': 'client_credentials', 'scope': 'media:write'})
    # O servidor calcula intencionalmente a interseção entre permissões solicitadas e permitidas.
    assert response.status_code == 200
    assert response.json.get('scope', '') == ''
    info = client.post('/oauth/introspect', auth=('media', 'test-only-secret'),
                       data={'token': response.json['access_token']}).json
    assert info['resources'] == [] and info['scope'] == ''

def test_introspection_clients_and_revocation_ownership(auth):
    _, client = auth
    response = client.post('/oauth/token', auth=('simulator', 'test-only-secret'),
                           data={'grant_type': 'client_credentials', 'scope': 'measurements:write'})
    token = response.json['access_token']
    assert client.post('/oauth/introspect', auth=('web', 'test-only-secret'), data={'token': token}).status_code == 403
    assert client.post('/oauth/introspect', auth=('media', 'wrong'), data={'token': token}).status_code == 401
    assert client.post('/oauth/revoke', auth=('worker', 'test-only-secret'), data={'token': token}).status_code == 200
    assert client.post('/oauth/introspect', auth=('measurements', 'test-only-secret'), data={'token': token}).json['active']
    client.post('/oauth/revoke', auth=('simulator', 'test-only-secret'), data={'token': token})
    assert not client.post('/oauth/introspect', auth=('measurements', 'test-only-secret'), data={'token': token}).json['active']


def test_user_id_remains_stable_after_username_change(auth):
    app, client = auth
    response, verifier = code(client)
    token = exchange(client, response, verifier).json['access_token']
    with sqlite3.connect(app.config['DB_PATH']) as db:
        user_id = db.execute('SELECT id FROM users WHERE username="operador"').fetchone()[0]
        import uuid
        assert str(uuid.UUID(user_id)) == user_id
        db.execute('UPDATE users SET username="outro.nome" WHERE id=?', (user_id,))
        assert db.execute('SELECT user_id FROM tokens WHERE hash=?', (hashlib.sha256(token.encode()).hexdigest(),)).fetchone()[0] == user_id
    info = client.post('/oauth/introspect', auth=('measurements', 'test-only-secret'), data={'token': token}).json
    assert info['active'] and info['sub'] == user_id
    response, verifier = code(client, user='outro.nome')
    assert exchange(client, response, verifier).status_code == 200
    with sqlite3.connect(app.config['DB_PATH']) as db:
        db.execute('DELETE FROM users WHERE id=?', (user_id,))
    assert not client.post('/oauth/introspect', auth=('measurements', 'test-only-secret'), data={'token': token}).json['active']


def test_legacy_schema_is_reset_once(auth):
    app, _ = auth
    path = app.config['DB_PATH']
    with sqlite3.connect(path) as db:
        db.executescript('DROP TABLE codes; DROP TABLE tokens; DROP TABLE users; CREATE TABLE users(username TEXT PRIMARY KEY,password TEXT,scope TEXT); INSERT INTO users VALUES("antigo","hash","media:read");')
    migrated = create_app({'TESTING': True, 'SECRET_KEY': 'test', 'DB_PATH': path})
    migrated.seed()
    with sqlite3.connect(path) as db:
        assert db.execute('SELECT count(*) FROM users WHERE username="antigo"').fetchone()[0] == 0
        ids = db.execute('SELECT id FROM users ORDER BY username').fetchall()
        assert len(ids) == 2
        assert db.execute('PRAGMA table_info(users)').fetchall()[0][1] == 'id'
    create_app({'TESTING': True, 'SECRET_KEY': 'test', 'DB_PATH': path}).seed()
    with sqlite3.connect(path) as db:
        assert db.execute('SELECT id FROM users ORDER BY username').fetchall() == ids
