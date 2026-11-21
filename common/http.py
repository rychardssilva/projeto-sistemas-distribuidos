import functools
import json
import os
import time
import uuid
from datetime import datetime

import requests
from flask import Flask, g, jsonify, request
from flask.json.provider import DefaultJSONProvider
from pymongo import MongoClient
from pymongo.errors import PyMongoError
from werkzeug.exceptions import HTTPException

class JSONProvider(DefaultJSONProvider):
    @staticmethod
    def default(obj):
        if isinstance(obj, datetime):
            return obj.isoformat()
        return DefaultJSONProvider.default(obj)

class APIError(Exception):
    def __init__(self, status, code, message):
        self.status, self.code, self.message = status, code, message

def app_base(name):
    app = Flask(name)
    app.json = JSONProvider(app)
    app.config['MAX_CONTENT_LENGTH'] = 11 * 1024 * 1024
    @app.before_request
    def begin():
        g.request_id = uuid.uuid4().hex
        supplied = request.headers.get('X-Request-ID', '')
        if len(supplied) == 32 and all(c in '0123456789abcdef' for c in supplied):
            g.request_id = supplied
        g.started = time.monotonic()
    @app.after_request
    def finish(response):
        response.headers['X-Request-ID'] = g.request_id
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['Cache-Control'] = 'no-store'
        if not request.path.startswith('/health/'):
            print(json.dumps({'service': name, 'request_id': g.request_id, 'operation': request.url_rule.rule if request.url_rule else 'unknown', 'method': request.method, 'status': response.status_code, 'duration_ms': round((time.monotonic()-g.started)*1000)}), flush=True)
        return response
    @app.errorhandler(Exception)
    def error(exc):
        if isinstance(exc, APIError):
            status, code, message = exc.status, exc.code, exc.message
        elif isinstance(exc, (ValueError, KeyError, TypeError)):
            status, code, message = 400, 'invalid_request', 'Dados inválidos; confira campos, valores e datas.'
        elif isinstance(exc, HTTPException):
            status, code, message = exc.code, 'http_error', exc.description
        elif isinstance(exc, (PyMongoError, requests.RequestException)):
            status, code, message = 503, 'dependency_unavailable', 'Serviço temporariamente indisponível'
        else:
            status, code, message = 500, 'internal_error', 'Falha interna; informe o request_id'
            print(json.dumps({'service': name, 'request_id': g.request_id, 'error_type': type(exc).__name__}), flush=True)
        return jsonify(code=code, message=message, request_id=g.request_id), status
    @app.get('/health/live')
    def live():
        return {'status': 'ok', 'service': name}
    return app

def database(name):
    client = MongoClient(os.environ['MONGO_URI'], tz_aware=True, serverSelectionTimeoutMS=3000, connectTimeoutMS=3000, socketTimeoutMS=10000)
    return client[name]

def protect(resource, scope):
    def decorator(fn):
        @functools.wraps(fn)
        def wrapped(*args, **kwargs):
            token = request.headers.get('Authorization', '')
            if not token.startswith('Bearer '):
                raise APIError(401, 'invalid_token', 'Autenticação necessária')
            try:
                response = requests.post(os.getenv('AUTH_URL', 'http://auth:8000') + '/oauth/introspect', auth=(resource, os.environ[resource.upper()+'_SECRET']), data={'token': token[7:]}, timeout=5)
                response.raise_for_status()
                identity = response.json()
            except (requests.RequestException, ValueError):
                raise APIError(503, 'auth_unavailable', 'Autorização indisponível')
            if not identity.get('active'):
                raise APIError(401, 'invalid_token', 'Sessão inválida ou expirada')
            if scope not in identity.get('scope', '').split() or resource not in identity.get('resources', []):
                raise APIError(403, 'insufficient_scope', 'Permissão insuficiente')
            g.identity = identity
            return fn(*args, **kwargs)
        return wrapped
    return decorator

def page():
    limit = int(request.args.get('limit', 20))
    offset = int(request.args.get('offset', 0))
    if not 1 <= limit <= 100 or not 0 <= offset <= 2**63-1:
        raise ValueError('Paginação inválida')
    return limit, offset

def clean(doc):
    if doc is None:
        raise APIError(404, 'not_found', 'Registro não encontrado')
    return {k: v for k, v in doc.items() if k != '_id'}

def service_token(client, scope):
    response = requests.post(os.getenv('AUTH_URL', 'http://auth:8000')+'/oauth/token', auth=(client, os.environ[client.upper().replace('-', '_')+'_SECRET']), data={'grant_type': 'client_credentials', 'scope': scope}, timeout=5)
    response.raise_for_status()
    return response.json()['access_token']
