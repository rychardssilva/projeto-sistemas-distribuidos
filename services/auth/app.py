"""Servidor de autorização Authlib. Os métodos dos modelos seguem os contratos OAuth2 da biblioteca."""
import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import time
import uuid
import click
from pathlib import Path
from urllib.parse import urlencode

from authlib.integrations.flask_oauth2 import AuthorizationServer
from authlib.oauth2.rfc6749 import grants
from authlib.oauth2.rfc6749.errors import OAuth2Error
from authlib.oauth2.rfc7636 import CodeChallenge
from authlib.oauth2.rfc6750 import BearerTokenGenerator
from authlib.jose import JsonWebToken, JoseError
from flask import redirect, render_template, request, session
from werkzeug.security import check_password_hash, generate_password_hash

from common.http import APIError, app_base, page
from common.sessions import SQLiteSessions
from services.auth.mirror import DatabaseMirror

READ = 'measurements:read media:read analysis:read'
ALL = READ + ' measurements:write media:write analysis:write'

def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()

class Record:
    def __init__(self, data):
        self.__dict__.update(data)

class User(Record):
    def get_user_id(self):
        return self.id

class Client(Record):
    def get_client_id(self): return self.client_id
    def get_default_redirect_uri(self): return self.redirect_uri
    def check_redirect_uri(self, uri): return bool(self.redirect_uri) and uri == self.redirect_uri
    def check_client_secret(self, value): return check_password_hash(self.secret, value)
    def check_endpoint_auth_method(self, method, endpoint): return method == 'client_secret_basic'
    def check_response_type(self, response_type): return self.client_id == 'web' and response_type == 'code'
    def check_grant_type(self, grant_type): return grant_type == self.grant_type
    def get_allowed_scope(self, scope): return ' '.join(s for s in (scope or '').split() if s in self.scope.split())

class Code(Record):
    def get_redirect_uri(self): return self.redirect_uri
    def get_scope(self): return self.scope
    def get_auth_time(self): return self.created


def create_app(test_config=None):
    app = app_base('auth')
    app.template_folder = str(Path(__file__).parent/'templates')
    app.config.update(SECRET_KEY=os.environ.get('AUTH_SECRET'), SESSION_COOKIE_NAME='sd_auth', OAUTH2_TOKEN_EXPIRES_IN={'authorization_code': 900, 'client_credentials': 900})
    if test_config: app.config.update(test_config)
    path = app.config.get('DB_PATH', os.getenv('AUTH_DB', '/data/auth.sqlite'))
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    app.session_interface = SQLiteSessions(path + '.sessions')
    def db():
        connection = sqlite3.connect(path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute('PRAGMA foreign_keys=ON')
        return connection
    with db() as conn:
        columns = {row['name'] for row in conn.execute('PRAGMA table_info(users)')}
        if columns and 'id' not in columns:
            # A troca de esquema reinicia as contas antigas, conforme a instalação acadêmica.
            conn.executescript('DROP TABLE IF EXISTS codes; DROP TABLE IF EXISTS tokens; DROP TABLE users; DROP TABLE IF EXISTS attempts;')
            with sqlite3.connect(path + '.sessions') as sessions:
                sessions.execute('DELETE FROM sessions')
        conn.executescript('''CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY NOT NULL,username TEXT UNIQUE NOT NULL,password TEXT NOT NULL,scope TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS clients(client_id TEXT PRIMARY KEY,secret TEXT,scope TEXT,grant_type TEXT,redirect_uri TEXT);
        CREATE TABLE IF NOT EXISTS codes(code TEXT PRIMARY KEY,client_id TEXT,user_id TEXT REFERENCES users(id) ON DELETE CASCADE,redirect_uri TEXT,scope TEXT,created REAL,code_challenge TEXT,code_challenge_method TEXT);
        CREATE TABLE IF NOT EXISTS tokens(hash TEXT PRIMARY KEY,client_id TEXT,user_id TEXT REFERENCES users(id) ON DELETE CASCADE,scope TEXT,expires REAL,revoked INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS attempts(key TEXT PRIMARY KEY,count INTEGER,reset REAL);''')
        conn.execute('CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT NOT NULL)')
        if not conn.execute('SELECT 1 FROM settings WHERE key="restricted_registration"').fetchone():
            # Contas públicas antigas não recebem administração automaticamente.
            conn.execute('UPDATE users SET scope=? WHERE username<>? AND scope LIKE ?', (READ, 'operador', '%:write%'))
            conn.execute('DELETE FROM tokens')
            conn.execute('DELETE FROM codes')
            conn.execute('INSERT INTO settings VALUES(?,?)', ('restricted_registration', '1'))
    mirror_directory = os.getenv('AUTH_MIRROR_DIR')
    mirror = DatabaseMirror(path, mirror_directory) if mirror_directory else None
    if mirror:
        mirror.start()
    def user(name):
        with db() as conn: row = conn.execute('SELECT * FROM users WHERE username=?', (name,)).fetchone()
        return User(dict(row)) if row else None
    def user_by_id(user_id):
        with db() as conn: row = conn.execute('SELECT * FROM users WHERE id=?', (user_id,)).fetchone()
        return User(dict(row)) if row else None
    def query_client(client_id):
        with db() as conn: row = conn.execute('SELECT * FROM clients WHERE client_id=?', (client_id,)).fetchone()
        return Client(dict(row)) if row else None
    def save_token(token, req):
        with db() as conn:
            conn.execute('INSERT INTO tokens(hash,client_id,user_id,scope,expires) VALUES(?,?,?,?,?)', (digest(token['access_token']), req.client.client_id, req.user.id if req.user else None, token.get('scope', ''), time.time()+token['expires_in']))
    server = AuthorizationServer(app, query_client=query_client, save_token=save_token)
    jwt = JsonWebToken(['HS256'])
    signing_key = app.config.get('JWT_SECRET') or os.getenv('AUTH_JWT_SECRET') or app.config['SECRET_KEY']
    issuer = os.getenv('PUBLIC_URL', 'http://127.0.0.1:8080').rstrip('/')+'/auth'
    def generate_access_token(client, grant_type, user=None, scope=None):
        now = int(time.time())
        claims = {'iss': issuer, 'aud': 'observatorio-api', 'sub': user.id if user else client.client_id,
                  'client_id': client.client_id, 'scope': scope or '', 'iat': now, 'nbf': now, 'exp': now+900,
                  'jti': str(uuid.uuid4()), 'principal_type': 'user' if user else 'client',
                  'role': ('administrador' if ':write' in user.scope else 'cliente') if user else 'servico'}
        return jwt.encode({'alg': 'HS256', 'typ': 'at+jwt'}, claims, signing_key).decode('ascii')
    server.register_token_generator('default', BearerTokenGenerator(generate_access_token, expires_generator=900))
    @app.errorhandler(OAuth2Error)
    def oauth_error(exc):
        return {'error': exc.error, 'error_description': exc.description}, exc.status_code
    class AuthorizationCode(grants.AuthorizationCodeGrant):
        TOKEN_ENDPOINT_AUTH_METHODS = ['client_secret_basic']
        def save_authorization_code(self, code, req):
            with db() as conn:
                conn.execute('INSERT INTO codes VALUES(?,?,?,?,?,?,?,?)', (digest(code), req.client.client_id, req.user.id, req.payload.redirect_uri, req.payload.scope, time.time(), req.payload.data.get('code_challenge'), req.payload.data.get('code_challenge_method')))
        def query_authorization_code(self, code, client):
            # Consome o código uma única vez, atomicamente, mesmo se a troca pelo token falhar depois.
            with db() as conn:
                row = conn.execute('DELETE FROM codes WHERE code=? AND client_id=? AND created>? RETURNING *', (digest(code), client.client_id, time.time()-60)).fetchone()
            return Code(dict(row)) if row else None
        def delete_authorization_code(self, authorization_code): pass
        def authenticate_user(self, authorization_code): return user_by_id(authorization_code.user_id)
    server.register_grant(AuthorizationCode, [CodeChallenge(required=True)])
    server.register_grant(grants.ClientCredentialsGrant)
    def csrf():
        session.setdefault('csrf', secrets.token_urlsafe(32))
        if request.method == 'POST' and not hmac.compare_digest(session['csrf'], request.form.get('csrf', '')):
            raise APIError(400, 'csrf_invalid', 'Formulário expirado')
        return session['csrf']
    def limit_attempts(action, maximum):
        key = digest(action+':'+(request.remote_addr or 'local'))
        with db() as conn:
            conn.execute('DELETE FROM attempts WHERE reset<?', (time.time(),))
            conn.execute('INSERT INTO attempts VALUES(?,1,?) ON CONFLICT(key) DO UPDATE SET count=count+1', (key, time.time()+60))
            count = conn.execute('SELECT count FROM attempts WHERE key=?', (key,)).fetchone()[0]
        return count <= maximum

    @app.route('/register', methods=['GET', 'POST'])
    def register():
        token = csrf()
        message, status, username = '', 200, ''
        role = 'leitor'
        if request.method == 'POST':
            role = request.form.get('role', 'leitor')
            username = request.form.get('username', '').strip().lower()
            password = request.form.get('password', '')
            if not limit_attempts('register', 5):
                message, status = 'Muitas tentativas. Aguarde um minuto e tente novamente.', 429
            elif role != 'leitor':
                message, status = 'O cadastro público permite somente contas de consulta.', 403
            elif not re.fullmatch(r'[a-z0-9][a-z0-9_.-]{2,31}', username):
                message, status = 'Use de 3 a 32 caracteres: letras sem acento, números, ponto, hífen ou sublinhado.', 400
            elif not 12 <= len(password) <= 128:
                message, status = 'A senha deve ter entre 12 e 128 caracteres.', 400
            elif password != request.form.get('password_confirm', ''):
                message, status = 'As senhas não coincidem.', 400
            else:
                try:
                    with db() as conn:
                        conn.execute('INSERT INTO users(id,username,password,scope) VALUES(?,?,?,?)', (str(uuid.uuid4()), username, generate_password_hash(password, method='scrypt'), READ))
                except sqlite3.IntegrityError:
                    message, status = 'Esse nome de usuário já está em uso. Escolha outro.', 409
                else:
                    if mirror:
                        mirror.refresh()
                    session['registered'] = True
                    session.pop('authorize_query', None)
                    session.pop('user_id', None)
                    return redirect('/login?profile=reader', code=303)
        return render_template('access.html', title='Crie sua conta', register=True, csrf=token, message=message, username=username, role=role, button='Criar conta'), status

    @app.route('/login', methods=['GET', 'POST'])
    def login():
        token = csrf()
        message = ''
        success = session.pop('registered', False)
        if request.method == 'POST':
            if not limit_attempts('login', 10):
                return render_template('access.html', title='Bem-vindo de volta', login=True, csrf=token, message='Muitas tentativas. Aguarde um minuto.', button='Entrar'), 429
            found = user(request.form.get('username', '').strip().lower())
            if found and check_password_hash(found.password, request.form.get('password', '')):
                app.session_interface.regenerate(session)
                session['user_id'] = found.id
                query = session.pop('authorize_query', '')
                return redirect('/auth/oauth/authorize?' + query if query else '/login?profile=reader')
            message = 'Usuário ou senha inválidos'
        return render_template('access.html', title='Bem-vindo de volta', login=True, csrf=token, message=message, success=success, button='Entrar')
    @app.route('/oauth/authorize', methods=['GET', 'POST'])
    def authorize():
        token = csrf()
        current = user_by_id(session.get('user_id'))
        if not current:
            session['authorize_query'] = request.query_string.decode()
            return redirect('/auth/login')
        if request.args.get('code_challenge_method') != 'S256' or not request.args.get('code_challenge'):
            raise APIError(400, 'invalid_request', 'PKCE S256 obrigatório')
        grant = server.get_consent_grant(end_user=current)
        allowed = set(current.scope.split())
        # Authlib lê request.scope do conteúdo enviado. Valide as permissões antes de responder.
        requested = grant.request.payload.scope or ''
        # A entrada padrão do site adapta a solicitação ao perfil real da conta.
        # Pedidos explícitos ou adulterados no POST continuam sujeitos ao bloqueio.
        if request.method=='GET' and request.args.get('client_id')=='web' and request.args.get('access_mode')=='account' and set(requested.split())==set(ALL.split()) and allowed==set(READ.split()):
            arguments=request.args.to_dict()
            arguments.update(scope=READ)
            arguments.pop('access_mode',None)
            return redirect('/auth/oauth/authorize?'+urlencode(arguments))
        if any(s not in allowed for s in requested.split()):
            session['authorize_query']=request.query_string.decode()
            return render_template('access.html',title='Acesso não permitido para esta conta',scope_error=True,csrf=token,message='Esta conta não possui as permissões solicitadas. Entre com acesso de leitura ou use outra conta autorizada.'),403
        if request.method == 'POST':
            return server.create_authorization_response(grant_user=current if request.form.get('approve') == 'yes' else None)
        permissions = [('Consultar medições, fotos e resultados', True), ('Enviar dados e solicitar análises', any(s.endswith(':write') for s in requested.split())), ('Administrar perfis de usuários', set(ALL.split()).issubset(requested.split()))]
        return render_template('access.html', title='Autorizar acesso', consent=True, permissions=permissions, csrf=token, button='Autorizar')
    @app.post('/oauth/token')
    def token(): return server.create_token_response()
    def authenticate_client():
        basic = request.authorization
        client = query_client(basic.username) if basic else None
        if not client or not client.check_client_secret(basic.password or ''):
            raise APIError(401, 'invalid_client', 'Cliente inválido')
        return client
    def token_identity(value):
        try:
            claims = jwt.decode(value, signing_key, claims_options={'iss': {'essential': True, 'value': issuer}, 'aud': {'essential': True, 'value': 'observatorio-api'}, 'exp': {'essential': True}, 'iat': {'essential': True}, 'nbf': {'essential': True}, 'sub': {'essential': True}, 'jti': {'essential': True}})
            claims.validate(leeway=0)
            if claims.header.get('typ') != 'at+jwt': return {'active': False}
        except (JoseError, ValueError, TypeError):
            return {'active': False}
        with db() as conn:
            row = conn.execute('SELECT * FROM tokens WHERE hash=? AND expires>? AND revoked=0', (digest(value), time.time())).fetchone()
        if not row: return {'active': False}
        current = user_by_id(row['user_id']) if row['user_id'] else None
        if row['user_id'] and (not current or not set(row['scope'].split()) <= set(current.scope.split())): return {'active': False}
        return {'active': True, 'client_id': row['client_id'], 'sub': row['user_id'] or row['client_id'], 'principal_type': 'user' if row['user_id'] else 'client', 'scope': row['scope'], 'exp': int(row['expires']), 'resources': sorted(set(s.split(':')[0] for s in row['scope'].split()))}
    @app.post('/oauth/introspect')
    def introspect():
        client = authenticate_client()
        if client.client_id not in ('measurements', 'media', 'analysis'):
            raise APIError(403, 'forbidden', 'Cliente sem acesso à introspecção')
        return token_identity(request.form.get('token', ''))
    def require_operator():
        bearer = request.headers.get('Authorization', '')
        identity = token_identity(bearer[7:]) if bearer.startswith('Bearer ') else {'active': False}
        if not identity.get('active'): raise APIError(401, 'invalid_token', 'Entre novamente para administrar usuários')
        if identity.get('principal_type') != 'user' or not set(ALL.split()) <= set(identity.get('scope', '').split()):
            raise APIError(403, 'operator_required', 'Somente operadores podem administrar usuários')
        return identity
    @app.get('/users')
    def list_users():
        identity = require_operator()
        limit, offset = page()
        with db() as conn:
            rows = conn.execute('SELECT id,username,scope FROM users ORDER BY username LIMIT ? OFFSET ?', (limit, offset)).fetchall()
            total = conn.execute('SELECT COUNT(*) FROM users').fetchone()[0]
        return {'items': [{'id': row['id'], 'username': row['username'], 'role': 'operador' if set(ALL.split()) <= set(row['scope'].split()) else 'leitor', 'is_current': row['id'] == identity['sub']} for row in rows], 'total': total, 'limit': limit, 'offset': offset}
    @app.post('/users/<user_id>/role')
    def change_user_role(user_id):
        # A reserva de escrita impede alterações concorrentes de removerem os acessos administrativos.
        with db() as conn:
            conn.execute('BEGIN IMMEDIATE')
            identity = require_operator()
            body = request.get_json()
            if not isinstance(body, dict) or set(body) != {'role'} or body['role'] not in ('leitor', 'operador'):
                raise APIError(400, 'invalid_role', 'Escolha leitor ou operador')
            found = conn.execute('SELECT id,username,scope FROM users WHERE id=?', (user_id,)).fetchone()
            if not found: raise APIError(404, 'user_not_found', 'Usuário não encontrado')
            scope = ALL if body['role'] == 'operador' else READ
            changed = set(found['scope'].split()) != set(scope.split())
            if found['id'] == identity['sub'] and changed:
                raise APIError(409, 'own_role_change', 'Seu próprio perfil deve ser alterado por outro operador')
            if changed:
                conn.execute('UPDATE users SET scope=? WHERE id=?', (scope, user_id))
                conn.execute('UPDATE tokens SET revoked=1 WHERE user_id=?', (user_id,))
                conn.execute('DELETE FROM codes WHERE user_id=?', (user_id,))
        if changed and mirror: mirror.refresh()
        return {'id': found['id'], 'username': found['username'], 'role': body['role'], 'changed': changed}
    @app.post('/oauth/revoke')
    def revoke():
        client = authenticate_client()
        with db() as conn:
            conn.execute('UPDATE tokens SET revoked=1 WHERE hash=? AND client_id=?', (digest(request.form.get('token', '')), client.client_id))
        return '', 200
    @app.route('/logout', methods=['GET', 'POST'])
    def logout():
        token = csrf()
        if request.method == 'POST':
            session.clear()
            return redirect('/')
        return render_template('access.html', title='Encerrar sua sessão', csrf=token, button='Confirmar saída')
    @app.get('/health/ready')
    def ready():
        with db() as conn: conn.execute('SELECT 1')
        return {'status': 'ready'}
    @app.cli.command('seed')
    def seed_command(): seed()
    @app.cli.command('set-role')
    @click.argument('username')
    @click.option('--role', type=click.Choice(['leitor', 'operador']), required=True)
    def set_role(username, role):
        found = user(username.strip().lower())
        if not found: raise click.ClickException('Usuário não encontrado; crie a conta pela interface primeiro')
        with db() as conn:
            conn.execute('UPDATE users SET scope=? WHERE id=?', (ALL if role == 'operador' else READ, found.id))
            conn.execute('UPDATE tokens SET revoked=1 WHERE user_id=?', (found.id,))
            conn.execute('DELETE FROM codes WHERE user_id=?', (found.id,))
        if mirror: mirror.refresh()
        click.echo('Perfil atualizado. O usuário deve entrar novamente.')
    def seed():
        with db() as conn:
            # A consulta direta aposentou a aplicação que importava leituras.
            conn.execute("UPDATE tokens SET revoked=1 WHERE client_id='collector'")
            conn.execute("DELETE FROM clients WHERE client_id='collector'")
            for name, env, scope in [('operador', 'OPERATOR_PASSWORD', ALL), ('leitor', 'READER_PASSWORD', READ)]:
                conn.execute('INSERT OR IGNORE INTO users(id,username,password,scope) VALUES(?,?,?,?)', (str(uuid.uuid4()), name, generate_password_hash(os.environ[env], method='scrypt'), scope))
            for name, scope, grant_type in [('web', ALL, 'authorization_code'), ('simulator', 'measurements:write', 'client_credentials'), ('drive-importer', 'measurements:read media:read media:write analysis:write', 'client_credentials'), ('worker', 'media:read analysis:write', 'client_credentials'), ('measurements', '', ''), ('media', '', ''), ('analysis', '', '')]:
                secret = os.environ['WEB_CLIENT_SECRET' if name == 'web' else name.upper().replace('-', '_')+'_SECRET']
                conn.execute('INSERT OR IGNORE INTO clients VALUES(?,?,?,?,?)', (name, generate_password_hash(secret), scope, grant_type, os.getenv('PUBLIC_URL', 'http://127.0.0.1:8080')+'/callback' if name == 'web' else ''))
            conn.execute("UPDATE clients SET scope='media:read analysis:write' WHERE client_id='worker'")
        if mirror:
            mirror.refresh()
    app.seed = seed
    return app
