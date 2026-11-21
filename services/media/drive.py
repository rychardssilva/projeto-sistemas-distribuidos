"""Configuração privada e controle persistente da entrada de fotos pelo Google Drive."""
import base64
import hashlib
import os
import re
import secrets
from datetime import timedelta
from urllib.parse import urlencode, urlsplit

import requests
from cryptography.fernet import Fernet, InvalidToken
from flask import g, request
from common.domain import utcnow
from common.http import APIError, protect, clean, page

SCOPE = 'https://www.googleapis.com/auth/drive.readonly'
TOKEN_URL = 'https://oauth2.googleapis.com/token'
AUTH_URL = 'https://accounts.google.com/o/oauth2/v2/auth'
DRIVE_URL = 'https://www.googleapis.com/drive/v3/files'


def cipher():
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(os.environ['MEDIA_SECRET'].encode()).digest()))


def seal(value):
    return cipher().encrypt(value.encode()).decode()


def unseal(value):
    try:
        return cipher().decrypt(value.encode()).decode()
    except (InvalidToken, AttributeError):
        raise APIError(503, 'drive_credentials_invalid', 'Reconecte a conta Google nas configurações') from None


def folder_id(value):
    if not isinstance(value, str): raise ValueError('Informe o link da pasta do Drive')
    value = (value or '').strip()
    if value.startswith('https://'):
        parsed = urlsplit(value)
        if parsed.hostname != 'drive.google.com':
            raise ValueError('Use o link de uma pasta do Google Drive')
        match = re.search(r'/folders/([A-Za-z0-9_-]+)', parsed.path)
        if not match:
            raise ValueError('O link deve apontar para uma pasta do Drive')
        value = match[1]
    if not re.fullmatch(r'[A-Za-z0-9_-]{5,200}', value):
        raise ValueError('Informe um link ou identificador válido da pasta')
    return value


def operator_only():
    if g.identity.get('principal_type') != 'user':
        raise APIError(403, 'operator_required', 'Configuração disponível somente para operadores')


def worker_only():
    if g.identity.get('client_id') != 'drive-importer':
        raise APIError(403, 'worker_required', 'Operação interna do importador de fotos')


def register_drive(app, db, validate_site):
    def payload():
        body = request.get_json()
        if not isinstance(body, dict): raise ValueError('Objeto JSON obrigatório')
        return body
    def config():
        return db.settings.find_one({'_id': 'google_drive'}) or {}

    def public_config():
        cfg = config()
        return {'configured': bool(cfg.get('client_id')), 'connected': bool(cfg.get('refresh_token')), 'enabled': bool(cfg.get('enabled')), 'folder_id': cfg.get('folder_id', ''), 'site_id': cfg.get('site_id', ''), 'folder_name': cfg.get('folder_name', ''), 'last_check_at': cfg.get('last_check_at'), 'last_error': cfg.get('last_error'), 'redirect_uri': os.getenv('PUBLIC_URL', 'http://127.0.0.1:8080').rstrip('/')+'/drive/callback'}

    @app.get('/drive/config')
    @protect('media', 'media:write')
    def drive_config():
        operator_only()
        return public_config()

    @app.post('/drive/config')
    @protect('media', 'media:write')
    def save_drive_config():
        operator_only()
        body = payload()
        cfg = config()
        update = {}
        if 'oauth_client' in body:
            client = body['oauth_client'].get('web', {}) if isinstance(body['oauth_client'], dict) else {}
            if not isinstance(client, dict): raise ValueError('Configuração OAuth inválida')
            identifier, secret = client.get('client_id', ''), client.get('client_secret', '')
            if not isinstance(identifier, str) or not identifier.endswith('.apps.googleusercontent.com') or not isinstance(secret, str) or not 8 <= len(secret) <= 1000:
                raise ValueError('Envie o JSON de um cliente OAuth Google do tipo Aplicativo da Web')
            update.update(client_id=identifier, client_secret=seal(secret))
            if identifier != cfg.get('client_id') or secret != unseal(cfg.get('client_secret', seal(''))):
                update.update(refresh_token=None, enabled=False)
        if 'folder' in body:
            update['folder_id'] = folder_id(body['folder'])
            update['folder_name'] = ''
        if 'site_id' in body:
            validate_site(body['site_id'])
            update['site_id'] = body['site_id']
        if 'enabled' in body:
            if not isinstance(body['enabled'], bool): raise ValueError('Ativação inválida')
            merged = {**cfg, **update}
            if body['enabled'] and not all(merged.get(k) for k in ('refresh_token', 'folder_id', 'site_id')):
                raise ValueError('Conecte o Google e configure a pasta e o local antes de ativar')
            update['enabled'] = body['enabled']
        update['updated_at'] = utcnow()
        db.settings.update_one({'_id': 'google_drive'}, {'$set': update}, upsert=True)
        return public_config()

    @app.post('/drive/authorize')
    @protect('media', 'media:write')
    def authorize_drive():
        operator_only()
        cfg = config()
        if not cfg.get('client_id'): raise ValueError('Envie primeiro o JSON OAuth do Google')
        state, verifier = secrets.token_urlsafe(32), secrets.token_urlsafe(48)
        db.drive_states.insert_one({'_id': hashlib.sha256(state.encode()).hexdigest(), 'user_id': g.identity['sub'], 'verifier': seal(verifier), 'expires_at': utcnow()+timedelta(minutes=10), 'client_id': cfg['client_id']})
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=')
        return {'url': AUTH_URL+'?'+urlencode({'client_id': cfg['client_id'], 'redirect_uri': public_config()['redirect_uri'], 'response_type': 'code', 'scope': SCOPE, 'state': state, 'access_type': 'offline', 'prompt': 'consent', 'code_challenge': challenge, 'code_challenge_method': 'S256'})}

    @app.post('/drive/callback')
    @protect('media', 'media:write')
    def callback_drive():
        operator_only()
        body = payload()
        state = str(body.get('state', ''))
        pending = db.drive_states.find_one_and_delete({'_id': hashlib.sha256(state.encode()).hexdigest(), 'user_id': g.identity['sub'], 'expires_at': {'$gt': utcnow()}})
        cfg = config()
        if not pending or pending['client_id'] != cfg.get('client_id'):
            raise APIError(400, 'drive_state_invalid', 'Autorização Google expirada; conecte novamente')
        if not isinstance(body.get('code'), str) or not body['code']:
            raise ValueError('Autorização Google cancelada ou incompleta')
        try:
            response = requests.post(TOKEN_URL, data={'code': body['code'], 'client_id': cfg['client_id'], 'client_secret': unseal(cfg['client_secret']), 'redirect_uri': public_config()['redirect_uri'], 'grant_type': 'authorization_code', 'code_verifier': unseal(pending['verifier'])}, timeout=15)
            if not response.ok: raise ValueError('O Google recusou a autorização; confira o cliente e o endereço de retorno')
            token = response.json()
            if SCOPE not in token.get('scope', '').split(): raise ValueError('Autorize a leitura do Drive para continuar')
            if not token.get('refresh_token'): raise ValueError('O Google não forneceu acesso contínuo; reconecte e conceda o acesso')
            db.settings.update_one({'_id': 'google_drive'}, {'$set': {'refresh_token': seal(token['refresh_token']), 'enabled': False, 'last_error': None}})
        except requests.RequestException:
            raise APIError(503, 'google_unavailable', 'Não foi possível comunicar com o Google') from None
        return public_config()

    @app.post('/drive/disconnect')
    @protect('media', 'media:write')
    def disconnect_drive():
        operator_only()
        db.settings.update_one({'_id': 'google_drive'}, {'$set': {'enabled': False}, '$unset': {'refresh_token': '', 'last_error': ''}})
        db.drive_states.delete_many({})
        return public_config()

    @app.get('/drive/items')
    @protect('media', 'media:write')
    def drive_items():
        operator_only()
        limit, offset = page()
        return {'items': [clean(row) for row in db.drive_imports.find({}, {'lease_owner': 0}).sort('updated_at', -1).skip(offset).limit(limit)], 'total': db.drive_imports.count_documents({}), 'limit': limit, 'offset': offset}

    @app.post('/drive/items/<file_id>/retry')
    @protect('media', 'media:write')
    def retry_drive_item(file_id):
        operator_only()
        result = db.drive_imports.update_one({'_id': file_id, 'status': 'failed'}, {'$set': {'attempts': 0, 'retry_at': utcnow(), 'updated_at': utcnow()}})
        if not result.matched_count: raise ValueError('Somente importações com falha podem ser repetidas')
        return {'status': 'retry_scheduled'}

    @app.get('/drive/worker/config')
    @protect('media', 'media:write')
    def worker_config():
        worker_only()
        cfg = config()
        if not cfg.get('enabled'): return {'enabled': False}
        return {'enabled': True, 'folder_id': cfg['folder_id'], 'site_id': cfg['site_id'], 'client_id': cfg['client_id'], 'client_secret': unseal(cfg['client_secret']), 'refresh_token': unseal(cfg['refresh_token'])}

    @app.post('/drive/worker/status')
    @protect('media', 'media:write')
    def worker_status():
        worker_only()
        body = payload()
        error = body.get('error')
        if error not in (None, 'google_access_failed', 'folder_access_failed', 'service_unavailable'):
            raise ValueError('Estado inválido')
        update = {'last_check_at': utcnow(), 'last_error': error}
        if isinstance(body.get('folder_name'), str): update['folder_name'] = body['folder_name'][:200]
        db.settings.update_one({'_id': 'google_drive'}, {'$set': update})
        return {'status': 'ok'}

    @app.post('/drive/worker/claim')
    @protect('media', 'media:write')
    def claim_drive_item():
        from pymongo import ReturnDocument
        from pymongo.errors import DuplicateKeyError
        worker_only()
        cfg, body = config(), payload()
        if not cfg.get('enabled') or body.get('folder_id') != cfg.get('folder_id') or body.get('site_id') != cfg.get('site_id'):
            raise APIError(409, 'drive_config_changed', 'Configuração da entrada de fotos alterada')
        identifier = body.get('file_id', '')
        if not isinstance(identifier, str) or not re.fullmatch(r'[A-Za-z0-9_-]{5,200}', identifier): raise ValueError('Identificador de arquivo inválido')
        now = utcnow()
        db.drive_imports.update_one({'_id': identifier, 'status': 'running', 'lease_until': {'$lt': now}, 'attempts': {'$gte': 3}}, {'$set': {'status': 'failed', 'error': 'service_unavailable', 'updated_at': now}})
        existing = db.drive_imports.find_one({'_id': identifier})
        if existing and (existing['status'] == 'imported' or existing.get('attempts', 0) >= 3): return {'claimed': False}
        if not existing:
            try:
                db.drive_imports.insert_one({'_id': identifier, 'file_id': identifier, 'filename': str(body.get('filename', 'Foto'))[:200], 'site_id': cfg['site_id'], 'status': 'pending', 'attempts': 0, 'retry_at': now, 'updated_at': now})
            except DuplicateKeyError: pass
        lease = secrets.token_urlsafe(24)
        row = db.drive_imports.find_one_and_update({'_id': identifier, '$or': [{'status': {'$in': ['pending', 'failed']}, 'retry_at': {'$lte': now}}, {'status': 'running', 'lease_until': {'$lt': now}}], 'attempts': {'$lt': 3}}, {'$set': {'status': 'running', 'lease_until': now+timedelta(minutes=10), 'lease_owner': lease, 'updated_at': now}, '$inc': {'attempts': 1}}, return_document=ReturnDocument.AFTER)
        return {'claimed': bool(row), 'lease': lease if row else None, 'site_id': row['site_id'] if row else None}

    @app.post('/drive/worker/items/<file_id>')
    @protect('media', 'media:write')
    def finish_drive_item(file_id):
        worker_only()
        body = payload()
        status = body.get('status')
        if status not in ('imported', 'failed'): raise ValueError('Estado inválido')
        error = body.get('error')
        if error not in (None, 'capture_metadata_missing', 'invalid_image', 'download_failed', 'analysis_pending', 'service_unavailable', 'image_too_large'):
            raise ValueError('Motivo inválido')
        result = db.drive_imports.update_one({'_id': file_id, 'status': 'running', 'lease_owner': body.get('lease'), 'lease_until': {'$gt': utcnow()}}, {'$set': {'status': status, 'image_id': body.get('image_id'), 'error': error, 'updated_at': utcnow(), 'retry_at': utcnow()+timedelta(minutes=2)}, '$unset': {'lease_owner': '', 'lease_until': ''}})
        if not result.matched_count: raise APIError(409, 'lease_expired', 'Reserva de importação expirada')
        return {'status': status}
