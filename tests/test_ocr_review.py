import copy
import time
import uuid
from unittest.mock import Mock

import pytest
from flask import g, render_template, session
from services.analysis import app as analysis
from services.web import app as web


def result():
    return {'ocr_words':[{'text':'Alecrim','confidence':95}], 'detections':[{'class':'potted plant','confidence':.8,'box':[0,0,100,100]}], 'duration_seconds':1,'image_size':[100,100]}


@pytest.fixture
def review_api(monkeypatch):
    job={'job_id':str(uuid.uuid4()),'image_id':str(uuid.uuid4()),'status':'succeeded','result':result()}
    identity={'active':True,'resources':['analysis'],'scope':web.READ+' measurements:write media:write analysis:write','principal_type':'user','sub':str(uuid.uuid4())}
    db=Mock();db.jobs.find_one.side_effect=lambda query:copy.deepcopy(job)
    def update(query,operation,**kwargs):
        expected=query.get('ocr_review_revision',0)
        if job.get('ocr_review_revision',0)!=expected:return None
        job.update(copy.deepcopy(operation['$set']))
        job.setdefault('ocr_review_history',[]).append(copy.deepcopy(operation['$push']['ocr_review_history']))
        return copy.deepcopy(job)
    db.jobs.find_one_and_update.side_effect=update
    monkeypatch.setenv('ANALYSIS_SECRET','test')
    monkeypatch.setattr(analysis,'database',lambda name:db)
    monkeypatch.setattr(analysis.requests,'post',Mock(return_value=Mock(json=lambda:identity,raise_for_status=lambda:None)))
    monkeypatch.setattr(analysis.requests,'get',Mock(return_value=Mock(status_code=200,json=lambda:{'status':'ready'})))
    return analysis.create_app().test_client(),job,identity,db


def test_only_human_operator_can_review_even_with_forged_request(review_api):
    client,job,identity,db=review_api;url='/jobs/'+job['job_id']+'/ocr-review'
    assert client.put(url,json={'text':'alterado','revision':0}).status_code==401
    identity['scope']=web.READ
    assert client.put(url,json={'text':'alterado','revision':0},headers={'Authorization':'Bearer test'}).status_code==403
    identity.update(scope=web.READ+' measurements:write media:write analysis:write',principal_type='client')
    assert client.put(url,json={'text':'alterado','revision':0},headers={'Authorization':'Bearer test'}).status_code==403
    db.jobs.find_one_and_update.assert_not_called()


def test_review_preserves_original_audit_and_rejects_stale_changes(review_api):
    client,job,identity,db=review_api;original=copy.deepcopy(job['result'])
    url='/jobs/'+job['job_id']+'/ocr-review';headers={'Authorization':'Bearer test'}
    saved=client.put(url,json={'text':'Alecrim Prostrado','revision':0},headers=headers)
    assert saved.status_code==200 and saved.json['ocr_review_revision']==1
    assert job['result']==original
    assert job['ocr_review']['reviewed_by']==identity['sub']
    assert len(job['ocr_review_history'])==1
    assert client.put(url,json={'text':'sobrescrever','revision':0},headers=headers).status_code==409
    assert job['ocr_review']['text']=='Alecrim Prostrado'
    assert client.put(url,json={'text':'','revision':1},headers=headers).status_code==200
    assert job['ocr_review']['text']=='' and len(job['ocr_review_history'])==2
    assert job['result']==original


@pytest.mark.parametrize('body',[{'text':'x'*5001,'revision':0},{'text':None,'revision':0},{'text':'x','revision':True},{'text':'x','revision':-1},{'text':'x','revision':0,'reviewed_by':'forjado'}])
def test_invalid_review_is_not_written(review_api,body):
    client,job,_,db=review_api
    assert client.put('/jobs/'+job['job_id']+'/ocr-review',json=body,headers={'Authorization':'Bearer test'}).status_code==400
    db.jobs.find_one_and_update.assert_not_called()


def test_unfinished_job_cannot_be_reviewed(review_api):
    client,job,_,db=review_api;job['status']='running'
    assert client.put('/jobs/'+job['job_id']+'/ocr-review',json={'text':'x','revision':0},headers={'Authorization':'Bearer test'}).status_code==409
    db.jobs.find_one_and_update.assert_not_called()


def test_reader_gets_new_card_and_review_but_no_editor(tmp_path,monkeypatch):
    monkeypatch.setenv('WEB_SECRET','test');monkeypatch.setenv('WEB_DB',str(tmp_path/'web.sqlite'))
    app=web.create_app()
    job={'job_id':str(uuid.uuid4()),'status':'succeeded','result':result(),'ocr_review':{'text':'Alecrim Prostrado','reviewed_at':'2026-11-30T15:00:00Z'},'ocr_review_revision':1}
    photo={'image_id':str(uuid.uuid4()),'site_id':'campo-01','captured_at':'2026-11-30T15:00:00Z','uploaded_at':'2026-11-30T15:00:01Z','source':'own_photo','status':'ready','match':{'measurement':{'temperature_c':25,'humidity_pct':60,'pressure_hpa':1013}},'analysis':job}
    with app.test_request_context('/'):
        html=render_template('detail.html',photo=photo,jobs=[job],match=None,analysis_pending=False)
        assert 'Texto revisado por operador' in html and 'Alecrim Prostrado' in html
        assert 'name="text"' not in html
        card=render_template('photo_summary.html',photo=photo)
        assert 'photo-metrics' in card and 'Texto revisado por operador' in card
        assert 'Alecrim Prostrado' in card
        session.update(token='test',expires=time.time()+900,scope=' '.join(web.OPERATOR_SCOPES))
        g.request_id='test'
        monkeypatch.setattr(web.requests,'request',Mock(return_value=Mock(ok=True,status_code=200,json=lambda:{'items':[]})))
        html=render_template('detail.html',photo=photo,jobs=[job],match=None,analysis_pending=False)
        assert 'name="text"' in html and 'Salvar revisão' in html
        assert 'Ver texto automático original' in html


def test_review_html_is_escaped(tmp_path,monkeypatch):
    monkeypatch.setenv('WEB_SECRET','test');monkeypatch.setenv('WEB_DB',str(tmp_path/'web.sqlite'))
    app=web.create_app()
    photo={'match':{'measurement':None},'analysis':{'status':'succeeded','result':result(),'ocr_review':{'text':'<script>alert(1)</script>'}}}
    with app.test_request_context('/'):
        html=render_template('photo_summary.html',photo=photo)
    assert '<script>alert(1)</script>' not in html and '&lt;script&gt;' in html
