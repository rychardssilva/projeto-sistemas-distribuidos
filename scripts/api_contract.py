"""Gera o contrato OpenAPI documentado para todas as rotas públicas de domínio."""
import json
from pathlib import Path

def main():
    paths = {}
    contracts = [
        ('/api/medicoes/vases', 'get', 'measurements:read', 'Listar vasos'),
        ('/api/medicoes/readings', 'get', 'measurements:read', 'Listar leituras imutáveis'),
        ('/api/medicoes/readings', 'post', 'measurements:write', 'Ingerir leitura com chave idempotente'),
        ('/api/medicoes/readings/{measurement_id}', 'get', 'measurements:read', 'Consultar leitura'),
        ('/api/medicoes/nearest', 'get', 'measurements:read', 'Correlacionar por ID ou horário'),
        ('/api/midia/images', 'get', 'media:read', 'Listar fotografias'),
        ('/api/midia/images', 'post', 'media:write', 'Upload privado idempotente'),
        ('/api/midia/images/{image_id}', 'get', 'media:read', 'Consultar metadados'),
        ('/api/midia/images/{image_id}/content', 'get', 'media:read', 'Ler bytes autorizados'),
        ('/api/analises/jobs', 'post', 'analysis:write', 'Enfileirar análise durável'),
        ('/api/analises/jobs', 'get', 'analysis:read', 'Listar histórico e contagens'),
        ('/api/analises/jobs/{job_id}', 'get', 'analysis:read', 'Consultar tarefa e resultado'),
        ('/api/analises/jobs/{job_id}/retry', 'post', 'analysis:write', 'Repetir tarefa falha dentro do limite'),
    ]
    error = {'description': 'Erro estruturado', 'content': {'application/json': {'schema': {'$ref': '#/components/schemas/Error'}}}}
    for path, method, scope, summary in contracts:
        operation = {'summary': summary, 'security': [{'oauth2': [scope]}], 'parameters': [], 'responses': {str(n): error for n in [400, 401, 403, 404, 409, 413, 503]}}
        operation['responses']['200'] = {'description': 'Sucesso ou repetição idempotente'}
        for key in ('measurement_id', 'image_id', 'job_id'):
            if '{'+key+'}' in path: operation['parameters'].append({'in': 'path', 'name': key, 'required': True, 'schema': {'type': 'string', 'format': 'uuid'}})
        if path.endswith(('/readings', '/images', '/jobs')) and method == 'get':
            for name, schema in [('limit', {'type': 'integer', 'minimum': 1, 'maximum': 100, 'default': 20}), ('offset', {'type': 'integer', 'minimum': 0, 'maximum': 2**63-1, 'default': 0})]:
                operation['parameters'].append({'in': 'query', 'name': name, 'schema': schema})
        if path.endswith('/readings') and method == 'get':
            for name in ['vase_id', 'from', 'to']: operation['parameters'].append({'in': 'query', 'name': name, 'schema': {'type': 'string'}})
        if path.endswith('/jobs') and method == 'get': operation['parameters'].append({'in': 'query', 'name': 'image_id', 'schema': {'type': 'string', 'format': 'uuid'}})
        if path.endswith('/nearest'):
            for name in ['vase_id', 'captured_at', 'capture_id', 'window']: operation['parameters'].append({'in': 'query', 'name': name, 'required': name in ('vase_id', 'captured_at'), 'schema': {'type': 'number', 'minimum': 0, 'maximum': 60, 'default': 5} if name == 'window' else {'type': 'string'}})
        if method == 'post' and path.endswith(('/readings', '/images')):
            operation['parameters'].append({'in': 'header', 'name': 'Idempotency-Key', 'required': True, 'schema': {'type': 'string', 'maxLength': 128}})
            operation['responses']['201'] = {'description': 'Criado e persistido'}
            schema = 'ReadingInput' if path.endswith('/readings') else 'ImageInput'
            operation['requestBody'] = {'required': True, 'content': {'application/json' if schema == 'ReadingInput' else 'multipart/form-data': {'schema': {'$ref': '#/components/schemas/'+schema}}}}
        if method == 'post' and path.endswith('/jobs'):
            operation['responses']['202'] = {'description': 'Tarefa persistida e enfileirada'}
            operation['requestBody'] = {'required': True, 'content': {'application/json': {'schema': {'type': 'object', 'required': ['image_id'], 'properties': {'image_id': {'type': 'string', 'format': 'uuid'}, 'pipeline_version': {'type': 'string', 'default': 'yolo11n-ocr-v1'}}}}}}
        paths.setdefault(path, {})[method] = operation
    meta = {'vase_id': {'type': 'string', 'enum': ['01', '02']}, 'captured_at': {'type': 'string', 'format': 'date-time', 'description': 'Fuso obrigatório'}, 'capture_id': {'type': 'string', 'maxLength': 128}}
    document = {'openapi': '3.0.3', 'info': {'title': 'SD Vasos', 'version': '0.1.0'}, 'servers': [{'url': 'http://127.0.0.1:8080'}], 'paths': paths, 'components': {'securitySchemes': {'oauth2': {'type': 'oauth2', 'flows': {'authorizationCode': {'authorizationUrl': '/auth/oauth/authorize', 'tokenUrl': '/auth/oauth/token', 'scopes': {s: s for _, _, s, _ in contracts}}, 'clientCredentials': {'tokenUrl': '/auth/oauth/token', 'scopes': {'measurements:write': 'Simulador', 'media:read': 'Worker'}}}}}, 'schemas': {'Error': {'type': 'object', 'required': ['code', 'message', 'request_id'], 'properties': {k: {'type': 'string'} for k in ['code', 'message', 'request_id']}}, 'ReadingInput': {'type': 'object', 'additionalProperties': False, 'required': ['vase_id', 'captured_at', 'sensor_id', 'temperature_c', 'humidity_pct', 'source'], 'properties': {**meta, 'sensor_id': {'type': 'string', 'maxLength': 100}, 'temperature_c': {'type': 'number', 'minimum': -50, 'maximum': 100}, 'humidity_pct': {'type': 'number', 'minimum': 0, 'maximum': 100}, 'source': {'type': 'string', 'enum': ['simulated', 'simulated_scenario']}}}, 'ImageInput': {'type': 'object', 'required': ['image', 'vase_id', 'captured_at', 'source'], 'properties': {**meta, 'image': {'type': 'string', 'format': 'binary', 'description': 'JPEG/PNG até 10 MiB e 20 megapixels'}, 'source': {'type': 'string', 'enum': ['own_photo', 'authorized_photo', 'reused_demo', 'synthetic_fixture', 'digitally_edited']}}}}}}
    Path('docs/openapi.json').write_text(json.dumps(document, ensure_ascii=False, indent=2), encoding='utf-8')

if __name__ == '__main__': main()
