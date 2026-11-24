import time
from unittest.mock import Mock
import pytest
import requests
from common.sites import normalize_site_id
from services.web.app import create_app


@pytest.fixture
def site_form(tmp_path, monkeypatch):
    monkeypatch.setenv('WEB_SECRET', 'test-only')
    monkeypatch.setenv('WEB_DB', str(tmp_path/'web.sqlite'))
    app = create_app()
    app.config['TESTING'] = True
    client = app.test_client()
    with client.session_transaction() as session:
        session.update(token='test-token', expires=time.time()+900, scope='measurements:read measurements:write media:write', csrf='test-csrf')
    writes = []
    outcome = {'status': 200, 'network_error': False}
    def backend(method, url, **kwargs):
        if method == 'POST' and url.endswith('/sites'):
            writes.append(kwargs['json'])
            if outcome['network_error']: raise requests.ConnectionError('Falha de teste')
            return Mock(status_code=outcome['status'], ok=outcome['status'] == 200, json=lambda: {'message': 'Serviço de medições indisponível'})
        if url.endswith('/drive/config'):
            return Mock(status_code=200, ok=True, json=lambda: {'configured': False, 'connected': False, 'enabled': False, 'folder_id': '', 'site_id': '', 'folder_name': '', 'last_error': None, 'redirect_uri': 'http://127.0.0.1:8080/drive/callback'})
        if url.endswith('/drive/items'):
            return Mock(status_code=200, ok=True, json=lambda: {'items': [], 'total': 0, 'limit': 20, 'offset': 0})
        if url.endswith('/sites'):
            return Mock(status_code=200, ok=True, json=lambda: {'items': []})
        raise AssertionError(url)
    monkeypatch.setattr('services.web.app.requests.request', backend)
    return client, writes, outcome


@pytest.mark.parametrize('given,expected', [('Campo 01', 'campo-01'), ('  Câmpo   01  ', 'campo-01'), ('estufa_05', 'estufa_05')])
def test_identifiers_accept_spaces_accents_and_uppercase(given, expected):
    assert normalize_site_id(given) == expected


def test_form_saves_normalized_id_and_preserves_display_name(site_form):
    client, writes, _ = site_form
    response = client.post('/sites', data={'csrf': 'test-csrf', 'site_id': 'Campo 01', 'name': 'Campo 01'})
    assert response.status_code == 302 and response.location == '/drive#site-form'
    assert writes == [{'site_id': 'campo-01', 'name': 'Campo 01'}]
    response = client.get(response.location)
    assert 'Local salvo com sucesso!' in response.text and 'value="campo-01"' in response.text and 'value="Campo 01"' in response.text


def test_validation_error_stays_in_open_form_and_preserves_fields(site_form):
    client, writes, _ = site_form
    response = client.post('/sites', data={'csrf': 'test-csrf', 'site_id': 'campo/01', 'name': 'Campo 01'})
    assert response.status_code == 400 and not writes
    assert 'id="site-form" open' in response.text
    assert 'id="site-error"' in response.text and 'role="alert"' in response.text
    assert 'value="campo/01"' in response.text and 'value="Campo 01"' in response.text
    assert 'Não foi possível concluir</h1>' not in response.text


@pytest.mark.parametrize('network_error', [False, True])
def test_service_failure_keeps_user_input_inline(site_form, network_error):
    client, writes, outcome = site_form
    outcome.update(status=503, network_error=network_error)
    response = client.post('/sites', data={'csrf': 'test-csrf', 'site_id': 'Campo 01', 'name': 'Campo 01'})
    assert response.status_code == 503 and len(writes) == 1
    assert 'id="site-error"' in response.text and 'value="Campo 01"' in response.text
    assert 'Do celular para o observatório.' in response.text


def test_expired_form_preserves_fields_and_issues_no_write(site_form):
    client, writes, _ = site_form
    response = client.post('/sites', data={'csrf': 'incorrect', 'site_id': 'Campo 01', 'name': 'Campo 01'})
    assert response.status_code == 400 and not writes
    assert 'O formulário expirou.' in response.text and 'value="Campo 01"' in response.text


def test_permission_failure_remains_forbidden(site_form):
    client, _, outcome = site_form
    outcome['status'] = 403
    response = client.post('/sites', data={'csrf': 'test-csrf', 'site_id': 'Campo 01', 'name': 'Campo 01'})
    assert response.status_code == 403
