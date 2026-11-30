import time
from unittest.mock import Mock
import pytest
import requests
from services.web.app import create_app


@pytest.fixture
def users_page(tmp_path, monkeypatch):
    monkeypatch.setenv('WEB_SECRET', 'test-secret')
    monkeypatch.setenv('WEB_DB', str(tmp_path/'web.sqlite'))
    app = create_app()
    client = app.test_client()
    with client.session_transaction() as session:
        session.update(token='private-token', csrf='test-csrf', expires=time.time()+900, scope='measurements:read media:read analysis:read measurements:write media:write analysis:write')
    rows = [{'id':'current-id', 'username':'operador', 'role':'operador', 'is_current':True}, {'id':'target-id', 'username':'nova.conta', 'role':'leitor', 'is_current':False}]
    writes, outcome = [], {'status':200}
    def request(method, url, **kwargs):
        if url.endswith('/sites'): return Mock(ok=True,status_code=200,json=lambda:{'items':[]})
        if method == 'GET' and url.endswith('/users'):
            return Mock(ok=True,status_code=200,json=lambda:{'items':rows, 'total':2, 'limit':20, 'offset':0})
        if method == 'POST' and url.endswith('/users/target-id/role'):
            writes.append(kwargs['json'])
            if outcome['status'] != 200: return Mock(ok=False,status_code=outcome['status'],json=lambda:{'message':'Não é possível alterar este perfil'})
            rows[1]['role']=kwargs['json']['role']
            return Mock(ok=True,status_code=200,json=lambda:{'id':'target-id','username':'nova.conta','role':rows[1]['role'],'changed':True})
        raise AssertionError(url)
    monkeypatch.setattr('services.web.app.requests.request', request)
    return client,writes,outcome


def test_operator_page_lists_roles_without_secrets_or_self_edit_form(users_page):
    client, _, _ = users_page
    page=client.get('/users')
    assert page.status_code==200 and 'Usuários e permissões' in page.text
    assert 'action="/users/target-id/role"' in page.text
    assert 'action="/users/current-id/role"' not in page.text
    assert 'private-token' not in page.text and 'name="password"' not in page.text


def test_web_role_change_is_csrf_protected_and_reports_success(users_page):
    client,writes,_=users_page
    assert client.post('/users/target-id/role',data={'role':'operador'}).status_code==400
    assert not writes
    response=client.post('/users/target-id/role',data={'csrf':'test-csrf','role':'operador'})
    assert response.status_code==302 and writes==[{'role':'operador'}]
    page=client.get(response.location)
    assert 'Perfil atualizado com sucesso!' in page.text and 'entrar novamente' in page.text


def test_role_update_error_is_shown_on_users_page(users_page):
    client,writes,outcome=users_page
    outcome['status']=409
    response=client.post('/users/target-id/role',data={'csrf':'test-csrf','role':'operador'})
    assert response.status_code==409 and 'Usuários e permissões' in response.text
    assert 'role="alert"' in response.text and 'Não é possível alterar este perfil' in response.text
    writes.clear()
    assert client.post('/users/target-id/role',data={'csrf':'test-csrf','role':'admin'}).status_code==400
    assert not writes


def test_users_service_unavailable_is_reported_inline(users_page, monkeypatch):
    client, _, _ = users_page
    def unavailable(*args, **kwargs):
        raise requests.ConnectionError('offline')
    monkeypatch.setattr('services.web.app.requests.request', unavailable)
    response = client.get('/users')
    assert response.status_code == 503
    assert 'Usuários e permissões' in response.text
    assert 'Lista de usuários temporariamente indisponível.' in response.text
