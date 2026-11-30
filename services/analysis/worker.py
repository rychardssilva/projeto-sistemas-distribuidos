import json
import os
import threading
import time
import uuid
from datetime import timedelta
import requests
from pymongo import ReturnDocument
from common.domain import utcnow
from common.http import database, service_token
from services.analysis.pipeline import Pipeline

def schedule_pending(version,token=None):
    token=token or service_token('worker','media:read analysis:write')
    headers={'Authorization':'Bearer '+token}
    media=os.getenv('MEDIA_URL','http://media:8000')
    analysis=os.getenv('ANALYSIS_URL','http://analysis:8000')
    response=requests.get(media+'/worker/analysis/pending',params={'version':version},headers=headers,timeout=10)
    response.raise_for_status()
    for photo in response.json()['items']:
        response=requests.post(analysis+'/jobs',json={'image_id':photo['image_id']},headers=headers,timeout=15)
        if response.status_code==404:continue
        response.raise_for_status()
        response=requests.post(media+'/worker/analysis/'+photo['image_id']+'/scheduled',json={'version':version},headers=headers,timeout=10)
        if response.status_code!=404:response.raise_for_status()

def main():
    db = database('analysis')
    pipeline = Pipeline()
    version = os.getenv('PIPELINE_VERSION', 'scene-yolov8n-enhanced-ocr-v8')
    next_schedule=0
    scheduling_token=None;scheduling_token_until=0
    while True:
        if time.monotonic()>=next_schedule:
            try:
                if scheduling_token is None or time.monotonic()>=scheduling_token_until:
                    scheduling_token=service_token('worker','media:read analysis:write');scheduling_token_until=time.monotonic()+600
                schedule_pending(version,scheduling_token)
            except Exception:
                scheduling_token=None
                print(json.dumps({'scheduler':'retry','message':'Agendamento automático será tentado novamente.'}),flush=True)
            next_schedule=time.monotonic()+10
        now = utcnow()
        # Uma queda na última tentativa deve se tornar uma falha final visível.
        db.jobs.update_many({'status': 'running', 'lease_until': {'$lt': now}, 'attempts': {'$gte': 3}}, {'$set': {'status': 'failed', 'error_code': 'lease_expired_attempts_exhausted', 'updated_at': now}})
        owner = uuid.uuid4().hex
        job = db.jobs.find_one_and_update({'pipeline_version': version, 'status': {'$in': ['queued', 'running']}, 'lease_until': {'$lte': now}, 'attempts': {'$lt': 3}}, {'$set': {'status': 'running', 'lease_owner': owner, 'lease_until': now+timedelta(seconds=45), 'updated_at': now}, '$inc': {'attempts': 1}}, sort=[('created_at', 1)], return_document=ReturnDocument.AFTER)
        if not job:
            time.sleep(2)
            continue
        stopped = threading.Event()
        guard = {'_id': job['_id'], 'lease_owner': owner, 'status': 'running'}
        def renew():
            while not stopped.wait(10):
                try:
                    update = db.jobs.update_one(guard, {'$set': {'lease_until': utcnow()+timedelta(seconds=45)}})
                    if update.matched_count != 1: return
                except Exception: return
        thread = threading.Thread(target=renew, daemon=True)
        thread.start()
        try:
            token = service_token('worker', 'media:read')
            response = requests.get(os.getenv('MEDIA_URL', 'http://media:8000')+'/images/'+job['image_id']+'/content', headers={'Authorization': 'Bearer '+token}, timeout=30)
            response.raise_for_status()
            result = pipeline.run(response.content, job['vase_id'])
            db.jobs.update_one({**guard, 'lease_until': {'$gt': utcnow()}}, {'$set': {'status': 'succeeded', 'result': result, 'error_code': None, 'updated_at': utcnow()}})
            print(json.dumps({'job_id': job['job_id'], 'status': 'succeeded', 'duration_seconds': result['duration_seconds']}), flush=True)
        except Exception as exc:
            transient = isinstance(exc, (requests.RequestException, TimeoutError))
            if isinstance(exc, requests.HTTPError) and exc.response is not None:
                transient = exc.response.status_code >= 500 or exc.response.status_code == 429
            retry = transient and job['attempts'] < 3
            db.jobs.update_one(guard, {'$set': {'status': 'queued' if retry else 'failed', 'error_code': type(exc).__name__, 'updated_at': utcnow(), 'lease_until': utcnow()+timedelta(seconds=5*job['attempts'])}})
            print(json.dumps({'job_id': job['job_id'], 'error_code': type(exc).__name__, 'retry': retry}), flush=True)
        finally:
            stopped.set()
            thread.join(timeout=2)

if __name__ == '__main__': main()
