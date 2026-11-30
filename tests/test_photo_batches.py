import time
import uuid
from unittest.mock import Mock
import pytest
from services.analysis import app as analysis
from services.web import app as web


@pytest.fixture
def analysis_api(monkeypatch):
    database=Mock();database.jobs.aggregate.return_value=[]
    monkeypatch.setattr(analysis,'database',lambda name:database)
    monkeypatch.setenv('ANALYSIS_SECRET','test')
    identity={'active':True,'scope':'analysis:read','resources':['analysis']}
    monkeypatch.setattr(analysis.requests,'post',Mock(return_value=Mock(json=lambda:identity)))
    return analysis.create_app().test_client(),database,identity


def test_latest_jobs_batch_is_read_protected_bounded_and_excludes_heavy_results(analysis_api):
    client,database,identity=analysis_api;identifier=str(uuid.uuid4())
    assert client.post('/jobs/latest',json={'image_ids':[identifier]}).status_code==401
    headers={'Authorization':'Bearer test'}
    for body in ({'image_ids':[]},{'image_ids':[identifier]*13},{'image_ids':['invalid']},{'image_ids':[identifier],'include_result':'yes'}):
        assert client.post('/jobs/latest',json=body,headers=headers).status_code==400
    database.jobs.aggregate.assert_not_called()
    assert client.post('/jobs/latest',json={'image_ids':[identifier]},headers=headers).status_code==200
    pipeline=database.jobs.aggregate.call_args.args[0]
    assert pipeline[0]['$match']=={'image_id':{'$in':[identifier]}}
    assert 'result.ocr' not in pipeline[-1]['$project']
    assert client.post('/jobs/latest',json={'image_ids':[identifier],'include_result':True},headers=headers).status_code==200
    assert database.jobs.aggregate.call_args.args[0][-1]['$project']['result.ocr_words']==1
    identity['scope']='media:read'
    assert client.post('/jobs/latest',json={'image_ids':[identifier]},headers=headers).status_code==403


def test_consultation_uses_two_batches_for_ten_photos_and_preserves_pagination(tmp_path,monkeypatch):
    monkeypatch.setenv('WEB_SECRET','test');monkeypatch.setenv('WEB_DB',str(tmp_path/'web.sqlite'))
    client=web.create_app().test_client()
    with client.session_transaction() as session:session.update(token='test',expires=time.time()+900,scope='measurements:read media:read analysis:read')
    photos=[{'image_id':str(uuid.uuid4()),'site_id':'campo-01','vase_id':'campo-01','captured_at':'2026-11-29T12:00:00Z','status':'ready'} for _ in range(10)]
    calls=[]
    def backend(method,url,**kwargs):
        calls.append((method,url,kwargs))
        if url.endswith('/readings'):data={'items':[],'total':30,'offset':kwargs['params'].get('offset',0),'limit':kwargs['params']['limit']}
        elif url.endswith('/images'):data={'items':[dict(photo) for photo in photos],'total':30,'offset':10,'limit':10}
        elif url.endswith('/associations'):data={'items':{photo['image_id']:{'measurement':None} for photo in photos}}
        elif url.endswith('/jobs/latest'):data={'items':{photo['image_id']:{'status':'queued'} for photo in photos}}
        elif url.endswith('/sites'):data={'items':[{'site_id':'campo-01','name':'Campo 01'}]}
        else:raise AssertionError(url)
        return Mock(status_code=200,ok=True,json=lambda:data)
    monkeypatch.setattr(web.requests,'request',backend)
    response=client.get('/consulta?tab=photos&start_date=2026-11-11&end_date=2026-11-30&photos_offset=10&sort=oldest')
    assert response.status_code==200
    assert len(calls)==4
    assert len(next(call[2]['json']['items'] for call in calls if call[1].endswith('/associations')))==10
    assert 'Página anterior' in response.text and 'Próxima página' in response.text
    assert 'offset=20' in response.text and 'offset=0' in response.text
    assert 'sort=oldest' in response.text and 'photos_offset=20' in response.text
    assert not any(call[1].endswith('/readings') for call in calls)
    calls.clear()
    response=client.get('/consulta?tab=measurements&start_date=2026-11-11&end_date=2026-11-30&measurements_offset=0&sort=oldest')
    assert response.status_code==200 and len(calls)==2
    assert not any(call[1].endswith('/images') for call in calls)
    assert 'measurements_offset=20' in response.text and 'sort=oldest' in response.text
    assert next(call[2]['params']['sort'] for call in calls if call[1].endswith('/readings'))=='oldest'
    assert next(call[2]['params']['limit'] for call in calls if call[1].endswith('/readings'))==20


def test_gallery_enriches_twenty_photos_in_bounded_batches(tmp_path,monkeypatch):
    monkeypatch.setenv('WEB_SECRET','test');monkeypatch.setenv('WEB_DB',str(tmp_path/'gallery.sqlite'))
    client=web.create_app().test_client()
    with client.session_transaction() as session:session.update(token='test',expires=time.time()+900,scope='measurements:read media:read analysis:read')
    photos=[{'image_id':str(uuid.uuid4()),'site_id':'campo-01','vase_id':'campo-01','captured_at':'2026-11-29T12:00:00Z','status':'ready','source':'own_photo'} for _ in range(20)]
    batches=[]
    def backend(method,url,**kwargs):
        if url.endswith('/images'):data={'items':[dict(photo) for photo in photos],'total':20,'offset':0,'limit':20}
        elif url.endswith('/associations'):
            batch=kwargs['json']['items'];assert len(batch)<=12;batches.append(len(batch))
            data={'items':{p['image_id']:{'measurement':{'temperature_c':31.73,'humidity_pct':55.2,'pressure_hpa':1024.74}} for p in batch}}
        elif url.endswith('/jobs/latest'):
            ids=kwargs['json']['image_ids'];assert len(ids)<=12 and kwargs['json']['include_result']
            data={'items':{identifier:{'status':'queued'} for identifier in ids}}
        elif url.endswith('/sites'):data={'items':[{'site_id':'campo-01','name':'Campo 01'}]}
        else:raise AssertionError(url)
        return Mock(status_code=200,ok=True,json=lambda:data)
    monkeypatch.setattr(web.requests,'request',backend)
    response=client.get('/images')
    assert response.status_code==200 and batches==[12,8]
    assert response.text.count('31.73')==20 and response.text.count('1024.74')==20
    assert response.text.count('Consultar coleta')==20
    assert response.text.count('Na fila')==20
    assert 'Texto reconhecido' not in response.text
