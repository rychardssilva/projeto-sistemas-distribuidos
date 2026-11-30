import hashlib
import io
import os
import re
import threading
import uuid
import warnings
import requests
import boto3
import click
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError
from flask import g, request, send_file
from PIL import Image, UnidentifiedImageError
from common.domain import timestamp, utcnow
from common.http import APIError, app_base, clean, database, page, protect
from common.sites import SITES
from common.photo_metadata import camera_capture
from services.media.drive import register_drive

Image.MAX_IMAGE_PIXELS = 20_000_000

def storage(access='read'):
    prefix = {'read': 'S3_READ', 'write': 'S3_WRITE', 'admin': 'S3'}[access]
    return boto3.client('s3', endpoint_url=os.getenv('S3_ENDPOINT', 'http://seaweedfs:8333'), aws_access_key_id=os.environ[prefix+'_ACCESS_KEY'], aws_secret_access_key=os.environ[prefix+'_SECRET_KEY'], region_name='us-east-1', config=Config(signature_version='s3v4', connect_timeout=3, read_timeout=10, retries={'max_attempts': 2}, request_checksum_calculation='when_required', response_checksum_validation='when_required', s3={'addressing_style': 'path'}))

def validate_image(data):
    if len(data) > 10*1024*1024: raise APIError(413, 'image_too_large', 'Máximo de 10 MiB')
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error', Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data)) as img:
                if img.format not in ('JPEG', 'PNG') or img.width*img.height > 20_000_000: raise ValueError('Formato ou dimensões inválidas')
                mime = Image.MIME[img.format]
                img.verify()
            # Para JPEG, verify() verifica apenas os cabeçalhos; decodifique os pixels antes de aceitar os bytes.
            with Image.open(io.BytesIO(data)) as decoded:
                decoded.load()
        return mime
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise ValueError('JPEG/PNG inválido')

def create_app():
    app = app_base('media')
    db, s3, bucket = database('media'), storage(), os.getenv('S3_BUCKET', 'photos')
    lock = threading.Lock()
    def validate_site(site):
        if not isinstance(site, str) or not re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,63}', site): raise ValueError('Selecione um local monitorado válido')
        if site in SITES or site in ('01', '02'): return
        response = requests.get(os.getenv('MEASUREMENTS_URL', 'http://measurements:8000')+'/sites/'+site, headers={'Authorization': request.headers['Authorization']}, timeout=5)
        if response.status_code == 404: raise ValueError('Local monitorado desconhecido')
        if response.status_code != 200: raise APIError(503, 'sites_unavailable', 'Não foi possível validar o local monitorado')
    register_drive(app, db, validate_site)
    @app.errorhandler(ClientError)
    @app.errorhandler(BotoCoreError)
    def s3_error(exc):
        print({'storage_error': exc.response.get('Error', {}).get('Code') if isinstance(exc, ClientError) else type(exc).__name__, 'request_id': g.request_id}, flush=True)
        return {'code': 'storage_unavailable', 'message': 'Armazenamento indisponível', 'request_id': g.request_id}, 503
    @app.cli.command('seed')
    def seed():
        try: s3.head_bucket(Bucket=bucket)
        except ClientError as exc:
            if str(exc.response['Error']['Code']) not in ('404', 'NoSuchBucket'): raise
            storage('admin').create_bucket(Bucket=bucket)
        db.images.create_index('image_id', unique=True)
        db.drive_states.create_index('expires_at', expireAfterSeconds=0)
        db.drive_imports.create_index([('status', 1), ('updated_at', -1)])
        db.images.create_index([('status',1),('analysis_scheduled_version',1),('uploaded_at',1)])
    @app.get('/health/ready')
    def ready():
        db.command('ping')
        s3.head_bucket(Bucket=bucket)
        return {'status': 'ready'}
    @app.post('/images')
    @protect('media', 'media:write')
    def upload():
        key = request.headers.get('Idempotency-Key', '')
        if not key or len(key) > 128: raise ValueError('Idempotency-Key obrigatório')
        data = request.files['image'].read(10*1024*1024+1)
        mime = validate_image(data)
        vase = request.form.get('site_id') or request.form.get('vase_id')
        validate_site(vase)
        source = request.form['source']
        if source not in ('own_photo', 'authorized_photo', 'reused_demo', 'synthetic_fixture', 'digitally_edited'): raise ValueError('Origem inválida')
        metadata = camera_capture(data)
        if not metadata and source == 'own_photo':
            raise APIError(400, 'capture_metadata_missing', 'A foto própria precisa da data original nos metadados. Envie o JPEG original da câmera, sem conversão ou captura de tela.')
        if not metadata:
            if not request.form.get('captured_at'):
                raise APIError(400, 'scenario_time_missing', 'Imagem de teste sem metadados: informe a data e hora do cenário')
            metadata = {'captured_at': timestamp(request.form['captured_at']), 'captured_at_source': 'manual_scenario', 'camera_offset_present': False}
        captured = metadata['captured_at']
        sha = hashlib.sha256(data).hexdigest()
        capture = request.form.get('capture_id') or None
        if capture is not None and len(capture) > 128: raise ValueError('capture_id inválido')
        fingerprint = hashlib.sha256(repr((sha, vase, captured.isoformat(), source, capture)).encode()).hexdigest()
        control = hashlib.sha256((g.identity['client_id']+'\0'+key).encode()).hexdigest()
        with lock:
            if g.identity['client_id'] == 'drive-importer':
                duplicate = db.images.find_one({'sha256': sha, 'site_id': vase, 'captured_at': captured, 'status': 'ready'})
                if duplicate: return clean(duplicate), 200
            doc = db.images.find_one({'_id': control})
            if doc and doc['status'] in ('deleting', 'deleted'): raise APIError(409, 'image_deleted', 'Foto excluída; envie novamente com uma nova chave')
            if doc and doc['fingerprint'] != fingerprint: raise APIError(409, 'idempotency_conflict', 'Chave já usada com outros dados')
            if doc and doc['status'] == 'ready': return clean(doc), 200
            if not doc:
                image_id = str(uuid.uuid4())
                doc = {'_id': control, 'image_id': image_id, 'site_id': vase, 'vase_id': vase, 'capture_id': capture, **metadata, 'uploaded_at': utcnow(), 'source': source, 'object_key': 'images/'+image_id, 'sha256': sha, 'size_bytes': len(data), 'content_type': mime, 'status': 'uploading', 'fingerprint': fingerprint}
                if g.identity['client_id'] == 'drive-importer': doc['drive_file_id'] = request.form.get('drive_file_id')
                db.images.insert_one(doc)
            try:
                storage('write').put_object(Bucket=bucket, Key=doc['object_key'], Body=data, ContentType=mime, Metadata={'sha256': sha})
                db.images.update_one({'_id': control}, {'$set': {'status': 'ready'}})
            except (BotoCoreError, ClientError):
                db.images.update_one({'_id': control}, {'$set': {'status': 'failed'}})
                raise
        doc['status'] = 'ready'
        return clean(doc), 201
    @app.get('/images')
    @protect('media', 'media:read')
    def images():
        limit, offset = page()
        query = {'status': {'$ne': 'deleted'}}
        if request.args.get('site_id'): query['site_id'] = request.args['site_id']
        bounds = {}
        if request.args.get('from'): bounds['$gte'] = timestamp(request.args['from'])
        if request.args.get('to'): bounds['$lte'] = timestamp(request.args['to'])
        if '$gte' in bounds and '$lte' in bounds and bounds['$gte'] > bounds['$lte']: raise ValueError('Período inválido')
        if bounds: query['captured_at'] = bounds
        return {'items': [clean(r) for r in db.images.find(query).sort('uploaded_at', -1).skip(offset).limit(limit)], 'total': db.images.count_documents(query), 'offset': offset, 'limit': limit}
    def worker_version(value):
        if g.identity.get('client_id')!='worker':raise APIError(403,'worker_required','Rota reservada ao processador de imagens')
        if not isinstance(value,str) or not re.fullmatch(r'[a-zA-Z0-9_-]{1,100}',value):raise ValueError('Versão inválida')
        return value
    @app.get('/worker/analysis/pending')
    @protect('media','media:read')
    def pending_analysis():
        version=worker_version(request.args.get('version'))
        query={'status':'ready','analysis_scheduled_version':{'$ne':version}}
        return {'items':[clean(row) for row in db.images.find(query,{'image_id':1,'_id':0}).sort('uploaded_at',1).limit(10)]}
    @app.post('/worker/analysis/<image_id>/scheduled')
    @protect('media','media:read')
    def analysis_scheduled(image_id):
        body=request.get_json()
        if not isinstance(body,dict):raise ValueError('Objeto JSON obrigatório')
        version=worker_version(body.get('version'))
        result=db.images.update_one({'image_id':image_id,'status':'ready'},{'$set':{'analysis_scheduled_version':version}})
        if not result.matched_count:raise APIError(404,'image_not_found','Foto não encontrada ou excluída')
        return '',204
    def find_image(image_id):
        doc = db.images.find_one({'image_id': image_id, 'status': {'$ne': 'deleted'}})
        if not doc: raise APIError(404, 'image_not_found', 'Foto não encontrada')
        return clean(doc)
    @app.get('/images/<image_id>')
    @protect('media', 'media:read')
    def image(image_id): return find_image(image_id)
    @app.delete('/images/<image_id>')
    @protect('media', 'media:write')
    def delete(image_id):
        if 'analysis:write' not in g.identity.get('scope', '').split():
            raise APIError(403, 'insufficient_scope', 'Excluir fotos requer media:write e analysis:write')
        # O marcador bloqueia novas análises e permite retomar uma exclusão parcial.
        with lock:
            doc = db.images.find_one({'image_id': image_id})
            if not doc: raise APIError(404, 'image_not_found', 'Foto não encontrada')
            if doc['status'] == 'deleted': return '', 204
            db.images.update_one({'_id': doc['_id']}, {'$set': {'status': 'deleting'}})
            response = requests.delete(os.getenv('ANALYSIS_URL', 'http://analysis:8000')+'/images/'+image_id+'/jobs', headers={'Authorization': request.headers['Authorization']}, timeout=10)
            if response.status_code != 204:
                raise APIError(response.status_code, 'analysis_delete_failed', 'Não foi possível excluir as análises. Tente excluir a foto novamente.')
            storage('write').delete_object(Bucket=bucket, Key=doc['object_key'])
            # Retém somente o controle de idempotência, sem arquivo ou metadados da cena.
            db.images.replace_one({'_id': doc['_id']}, {'_id': doc['_id'], 'image_id': image_id, 'status': 'deleted', 'fingerprint': doc['fingerprint']})
        return '', 204
    @app.get('/images/<image_id>/content')
    @protect('media', 'media:read')
    def content(image_id):
        doc = find_image(image_id)
        if doc['status'] != 'ready': raise APIError(409, 'image_not_ready', 'Foto ainda não está pronta')
        obj = s3.get_object(Bucket=bucket, Key=doc['object_key'])
        data = obj['Body'].read()
        if hashlib.sha256(data).hexdigest() != doc['sha256']: raise APIError(503, 'integrity_failure', 'Falha de integridade da imagem')
        return send_file(io.BytesIO(data), mimetype=doc['content_type'])
    @app.cli.command('reconcile')
    @click.option('--dry-run', is_flag=True, help='Only diagnose; do not modify metadata.')
    def reconcile(dry_run):
        # Repara apenas metadados após validar o hash completo; nunca exclui os bytes originais.
        known = set()
        for doc in db.images.find():
            if doc['status'] in ('deleting', 'deleted'): continue
            known.add(doc['object_key'])
            if doc['status'] != 'ready':
                try:
                    data = s3.get_object(Bucket=bucket, Key=doc['object_key'])['Body'].read()
                    valid = hashlib.sha256(data).hexdigest() == doc['sha256']
                    if valid and not dry_run: db.images.update_one({'_id': doc['_id']}, {'$set': {'status': 'ready'}})
                    outcome = ('recoverable' if dry_run else 'recovered') if valid else 'hash mismatch'
                    click.echo(f"{doc['image_id']}: {outcome}")
                except ClientError: click.echo(f"{doc['image_id']}: object missing; retry upload with same key")
        for batch in s3.get_paginator('list_objects_v2').paginate(Bucket=bucket):
            for item in batch.get('Contents', []):
                if item['Key'] not in known: click.echo('orphan retained: '+item['Key'])
    return app
