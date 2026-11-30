from unittest.mock import Mock
import requests
import pytest
from services.analysis import worker
from services.media import app as media
from services.web import app as web
import time


def test_scheduler_acknowledges_only_after_job_creation(monkeypatch):
    monkeypatch.setattr(worker,'service_token',lambda client,scope:'technical-token')
    monkeypatch.setattr(worker.requests,'get',Mock(return_value=Mock(json=lambda:{'items':[{'image_id':'photo'}]})))
    post=Mock(side_effect=[Mock(status_code=202),Mock(status_code=204)])
    monkeypatch.setattr(worker.requests,'post',post)
    worker.schedule_pending('test-v6')
    assert post.call_count==2
    assert post.call_args_list[0].args[0].endswith('/jobs')
    assert post.call_args_list[1].args[0].endswith('/worker/analysis/photo/scheduled')
    post.reset_mock();post.side_effect=requests.ConnectionError('unavailable')
    with pytest.raises(requests.ConnectionError):worker.schedule_pending('test-v6')
    assert post.call_count==1


def test_pending_media_routes_are_worker_only_and_do_not_resurrect_deleted_photo(monkeypatch):
    database=Mock();database.images.find.return_value.sort.return_value.limit.return_value=[{'image_id':'photo'}]
    monkeypatch.setattr(media,'database',lambda name:database)
    monkeypatch.setattr(media,'storage',lambda *args:Mock())
    monkeypatch.setenv('MEDIA_SECRET','test')
    identity={'active':True,'scope':'media:read','resources':['media'],'client_id':'web'}
    monkeypatch.setattr(media.requests,'post',Mock(return_value=Mock(json=lambda:identity)))
    client=media.create_app().test_client();headers={'Authorization':'Bearer test'}
    assert client.get('/worker/analysis/pending?version=v6',headers=headers).status_code==403
    identity['client_id']='worker'
    assert client.get('/worker/analysis/pending?version=v6',headers=headers).json['items']==[{'image_id':'photo'}]
    assert client.get('/worker/analysis/pending?version=invalid!',headers=headers).status_code==400
    database.images.update_one.return_value.matched_count=0
    assert client.post('/worker/analysis/photo/scheduled',json={'version':'v6'},headers=headers).status_code==404
    assert database.images.update_one.call_args.args[0]=={'image_id':'photo','status':'ready'}


def test_pending_analysis_refreshes_even_with_a_matching_measurement(tmp_path,monkeypatch):
    monkeypatch.setenv('WEB_SECRET','test');monkeypatch.setenv('WEB_DB',str(tmp_path/'web.sqlite'))
    monkeypatch.setenv('PIPELINE_VERSION','test-v6')
    client=web.create_app().test_client()
    with client.session_transaction() as session:session.update(token='test',expires=time.time()+900,scope='media:read media:write analysis:read analysis:write measurements:read')
    photo={'image_id':'photo','site_id':'estufa-01','captured_at':'2026-11-29T12:00:00Z','uploaded_at':'2026-11-29T12:00:00Z','source':'digitally_edited','captured_at_source':'manual_scenario'}
    job={'job_id':'queued','status':'queued','pipeline_version':'test-v6','error_code':None,'attempts':0}
    def backend(method,url,**kwargs):
        if url.endswith('/images/photo'):data=photo
        elif url.endswith('/nearest'):data={'measurement':{'temperature_c':25,'humidity_pct':60,'pressure_hpa':1013,'captured_at':photo['captured_at']},'window_seconds':600,'delta_ms':0}
        elif url.endswith('/jobs'):data={'items':[job]}
        elif url.endswith('/jobs/queued'):data=job
        elif url.endswith('/sites'):data={'items':[]}
        else:raise AssertionError(url)
        return Mock(status_code=200,ok=True,json=lambda:data)
    monkeypatch.setattr(web.requests,'request',backend)
    response=client.get('/images/photo')
    assert response.status_code==200
    assert 'detail.js' in response.text and 'data-refresh-seconds="5"' in response.text
    assert 'A análise é automática' in response.text
    assert 'Solicitar análise</button>' not in response.text
