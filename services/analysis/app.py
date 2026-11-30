import os
import uuid
import requests
from flask import g, request
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError
from common.domain import utcnow
from common.http import APIError, app_base, clean, database, page, protect

def create_app():
    app, db = app_base('analysis'), database('analysis')
    @app.cli.command('seed')
    def seed():
        db.jobs.create_index([('image_id', 1), ('pipeline_version', 1)], unique=True)
        db.jobs.create_index('job_id', unique=True)
        db.jobs.create_index([('status', 1), ('lease_until', 1)])
        db.jobs.create_index([('image_id', 1), ('created_at', -1)])
        db.jobs.update_many({'pipeline_version': {'$ne': os.getenv('PIPELINE_VERSION', 'scene-yolov8n-enhanced-ocr-v8')}, 'status': {'$in': ['queued', 'running']}}, {'$set': {'status': 'failed', 'error_code': 'pipeline_retired', 'updated_at': utcnow()}})
    @app.get('/health/ready')
    def ready():
        db.command('ping')
        return {'status': 'ready'}
    @app.post('/jobs')
    @protect('analysis', 'analysis:write')
    def submit():
        body = request.get_json()
        if not isinstance(body, dict) or not isinstance(body.get('image_id'), str): raise ValueError('image_id deve ser uma string UUID')
        if set(body) - {'image_id', 'pipeline_version'}: raise ValueError('Campos desconhecidos')
        image_id = str(uuid.UUID(body['image_id']))
        version = body.get('pipeline_version', os.getenv('PIPELINE_VERSION', 'scene-yolov8n-enhanced-ocr-v8'))
        if version != os.getenv('PIPELINE_VERSION', 'scene-yolov8n-enhanced-ocr-v8'): raise ValueError('Versão de pipeline não disponível')
        response = requests.get(os.getenv('MEDIA_URL', 'http://media:8000')+'/images/'+image_id, headers={'Authorization': request.headers['Authorization']}, timeout=5)
        if response.status_code != 200: raise APIError(response.status_code, 'image_access_failed', 'Não foi possível acessar a foto')
        image = response.json()
        if image['status'] != 'ready': raise APIError(409, 'image_not_ready', 'Foto ainda não está pronta')
        job = {'job_id': str(uuid.uuid4()), 'image_id': image_id, 'vase_id': image['vase_id'], 'pipeline_version': version, 'status': 'queued', 'attempts': 0, 'lease_until': utcnow(), 'created_at': utcnow(), 'updated_at': utcnow(), 'error_code': None}
        try: db.jobs.insert_one(job)
        except DuplicateKeyError: return clean(db.jobs.find_one({'image_id': image_id, 'pipeline_version': version})), 200
        # A foto pode ter sido excluída entre a consulta inicial e a inserção.
        response = requests.get(os.getenv('MEDIA_URL', 'http://media:8000')+'/images/'+image_id, headers={'Authorization': request.headers['Authorization']}, timeout=5)
        if response.status_code == 404 or (response.status_code == 200 and response.json()['status'] != 'ready'):
            db.jobs.delete_many({'image_id': image_id})
            raise APIError(409, 'image_not_ready', 'Foto excluída ou indisponível')
        if response.status_code != 200: raise APIError(503, 'image_check_failed', 'Não foi possível confirmar o estado da foto')
        return clean(job), 202
    @app.delete('/images/<image_id>/jobs')
    @protect('analysis', 'analysis:write')
    def delete_image_jobs(image_id):
        # Não aceite apagar histórico de uma foto que continua ativa.
        response = requests.get(os.getenv('MEDIA_URL', 'http://media:8000')+'/images/'+image_id, headers={'Authorization': request.headers['Authorization']}, timeout=5)
        if response.status_code != 200: raise APIError(response.status_code, 'image_access_failed', 'Não foi possível consultar a foto')
        if response.json()['status'] != 'deleting': raise APIError(409, 'image_not_deleting', 'Inicie a exclusão pela API de fotos')
        db.jobs.delete_many({'image_id': image_id})
        return '', 204
    @app.get('/jobs')
    @protect('analysis', 'analysis:read')
    def jobs():
        limit, offset = page()
        query = {'image_id': request.args['image_id']} if request.args.get('image_id') else {}
        counts = {state: db.jobs.count_documents({**query, 'status': state}) for state in ('queued', 'running', 'succeeded', 'failed')}
        return {'items': [clean(j) for j in db.jobs.find(query, {'result': 0}).sort('created_at', -1).skip(offset).limit(limit)], 'counts': counts, 'total': sum(counts.values()), 'limit': limit, 'offset': offset}
    @app.post('/jobs/latest')
    @protect('analysis', 'analysis:read')
    def latest_jobs():
        body=request.get_json()
        if not isinstance(body,dict) or set(body)-{'image_ids','include_result'}: raise ValueError('Objeto de consulta inválido')
        identifiers=body.get('image_ids')
        if not isinstance(identifiers,list) or not 1<=len(identifiers)<=12: raise ValueError('Informe de uma a doze fotografias')
        if any(not isinstance(value,str) for value in identifiers): raise ValueError('Identificadores inválidos')
        identifiers=list(dict.fromkeys(str(uuid.UUID(value)) for value in identifiers))
        include_result=body.get('include_result',False)
        if not isinstance(include_result,bool): raise ValueError('include_result deve ser booleano')
        projection={'_id':0,'image_id':1,'job_id':1,'status':1,'created_at':1,'updated_at':1,'error_code':1}
        if include_result:
            projection.update({'result.ocr':1,'result.ocr_words':1,'result.detections':1,'result.ocr_mode':1,'result.ocr_executed':1,'ocr_review':1,'ocr_review_revision':1})
        jobs=db.jobs.aggregate([
            {'$match':{'image_id':{'$in':identifiers}}},
            {'$sort':{'created_at':-1,'job_id':1}},
            {'$group':{'_id':'$image_id','job':{'$first':'$$ROOT'}}},
            {'$replaceRoot':{'newRoot':'$job'}},
            {'$project':projection},
        ])
        return {'items':{job['image_id']:job for job in jobs}}
    @app.get('/jobs/<job_id>')
    @protect('analysis', 'analysis:read')
    def job(job_id): return clean(db.jobs.find_one({'job_id': job_id}))
    @app.put('/jobs/<job_id>/ocr-review')
    @protect('analysis', 'analysis:write')
    def review_ocr(job_id):
        # Revisão humana não pode ser feita por importadores ou pelo worker.
        operator_scopes={'measurements:write','media:write','analysis:write'}
        if g.identity.get('principal_type')!='user' or not operator_scopes<=set(g.identity.get('scope','').split()):
            raise APIError(403,'operator_required','Somente operadores podem revisar o texto.')
        job_id=str(uuid.UUID(job_id))
        body=request.get_json()
        if not isinstance(body,dict) or set(body)!={'text','revision'}:raise ValueError('Informe texto e revisão')
        text=body['text'];revision=body['revision']
        if not isinstance(text,str) or len(text)>5000 or any(ord(c)<32 and c not in '\n\r\t' for c in text):raise ValueError('Texto inválido ou maior que 5000 caracteres')
        if isinstance(revision,bool) or not isinstance(revision,int) or not 0<=revision<2**31:raise ValueError('Revisão inválida')
        found=clean(db.jobs.find_one({'job_id':job_id}))
        if found['status']!='succeeded' or not isinstance(found.get('result'),dict):
            raise APIError(409,'analysis_not_complete','Aguarde a conclusão da análise antes de revisar.')
        response=requests.get(os.getenv('MEDIA_URL','http://media:8000')+'/images/'+found['image_id'],headers={'Authorization':request.headers['Authorization']},timeout=5)
        if response.status_code!=200:raise APIError(response.status_code,'image_access_failed','Não foi possível acessar a foto.')
        if response.json().get('status')!='ready':raise APIError(409,'image_not_ready','Foto indisponível para revisão.')
        review={'text':text.strip(),'reviewed_at':utcnow(),'reviewed_by':g.identity['sub'],'revision':revision+1}
        query={'job_id':job_id,'status':'succeeded'}
        if revision==0:query['$or']=[{'ocr_review_revision':0},{'ocr_review_revision':{'$exists':False}}]
        else:query['ocr_review_revision']=revision
        updated=db.jobs.find_one_and_update(query,{'$set':{'ocr_review':review,'ocr_review_revision':revision+1},'$push':{'ocr_review_history':review}},return_document=ReturnDocument.AFTER)
        if updated is None:raise APIError(409,'review_conflict','Outro operador atualizou o texto. Confira a revisão atual antes de salvar novamente.')
        return {'job_id':job_id,'ocr_review':review,'ocr_review_revision':revision+1}
    @app.post('/jobs/<job_id>/retry')
    @protect('analysis', 'analysis:write')
    def retry(job_id):
        found = clean(db.jobs.find_one({'job_id': job_id}))
        if found['pipeline_version'] != os.getenv('PIPELINE_VERSION', 'scene-yolov8n-enhanced-ocr-v8'):
            raise APIError(409, 'pipeline_retired', 'Análise de versão anterior; solicite uma nova análise da foto')
        if found['status'] != 'failed': return found, 200
        if found['attempts'] >= 3: raise APIError(409, 'attempts_exhausted', 'Limite de três tentativas; corrija a causa e prepare nova versão de pipeline')
        db.jobs.update_one({'job_id': job_id, 'status': 'failed'}, {'$set': {'status': 'queued', 'lease_until': utcnow(), 'updated_at': utcnow(), 'error_code': None}})
        return clean(db.jobs.find_one({'job_id': job_id})), 202
    return app
