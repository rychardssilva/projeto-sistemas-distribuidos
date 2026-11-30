from services.web.app import create_app, capture_time, period_query


def test_capture_time_accepts_local_input_without_changing_existing_instants():
    assert capture_time('2026-11-17T15:10:25') == '2026-11-17T18:10:25+00:00'
    assert capture_time('2026-11-17T15:10') == '2026-11-17T18:10:00+00:00'
    assert capture_time('2026-11-17T15:10:25-03:00') == '2026-11-17T18:10:25+00:00'
    assert capture_time('2026-11-17T18:10:25Z') == '2026-11-17T18:10:25+00:00'


def test_period_uses_capture_calendar_and_includes_entire_last_day():
    import pytest
    from common.http import APIError
    filters, query = period_query({'start_date': '2026-11-20', 'site_id': 'estufa-02'})
    assert query['from'] == '2026-11-20T00:00:00-03:00'
    assert query['to'] == '2026-11-20T23:59:59.999999-03:00'
    assert query['site_id'] == 'estufa-02'
    _, query = period_query({'start_date': '2026-11-20', 'end_date': '2026-11-22'})
    assert query['to'].startswith('2026-11-22T23:59:59')
    with pytest.raises(APIError): period_query({'start_date': '2026-11-22', 'end_date': '2026-11-20'})
    filters,query=period_query({'start_date':'2026-11-20','sort':'oldest','offset':'10'})
    assert filters['sort']==query['sort']=='oldest' and query['offset']=='10'
    with pytest.raises(APIError):period_query({'sort':'invalid'})

def test_state_csrf_and_opaque_session(tmp_path, monkeypatch):
    monkeypatch.setenv('WEB_SECRET', 'test-only')
    monkeypatch.setenv('WEB_DB', str(tmp_path/'web.sqlite'))
    app = create_app()
    app.config['TESTING'] = True
    client = app.test_client()
    response = client.get('/login')
    cookie = response.headers['Set-Cookie']
    assert 'HttpOnly' in cookie and 'SameSite=Lax' in cookie
    assert 'token' not in cookie and 'verifier' not in cookie
    assert 'code_challenge_method=S256' in response.location
    assert 'access_mode=account' in response.location
    reader_login=client.get('/login?profile=reader')
    assert 'access_mode=account' not in reader_login.location
    assert client.get('/callback?state=wrong&code=wrong').status_code == 400
    assert client.post('/logout').status_code == 400

def test_templates_compile(tmp_path, monkeypatch):
    monkeypatch.setenv('WEB_SECRET', 'test-only')
    monkeypatch.setenv('WEB_DB', str(tmp_path/'web.sqlite'))
    app = create_app()
    for template in app.jinja_env.list_templates():
        app.jinja_env.get_template(template)


def test_old_measurement_page_redirects_to_consultations_with_filters(tmp_path,monkeypatch):
    monkeypatch.setenv('WEB_SECRET','test-only');monkeypatch.setenv('WEB_DB',str(tmp_path/'web.sqlite'))
    response=create_app().test_client().get('/readings?site_id=estufa-01&sort=oldest&offset=10')
    assert response.status_code==302
    assert response.location.startswith('/consulta?')
    assert all(part in response.location for part in ('tab=measurements','site_id=estufa-01','sort=oldest','offset=10'))


def test_page_titles_identify_each_screen(tmp_path,monkeypatch):
    monkeypatch.setenv('WEB_SECRET','test-only');monkeypatch.setenv('WEB_DB',str(tmp_path/'titles.sqlite'))
    app=create_app()
    expected={'dashboard':'Vis\u00e3o geral','consultation':'Consultas','images':'Fotografias','detail':'Detalhes da coleta','drive':'Fotos pelo celular','users':'Usu\u00e1rios','welcome':'In\u00edcio'}
    with app.test_request_context('/'):
        for name,title in expected.items():
            template=app.jinja_env.get_template(name+'.html')
            assert ''.join(template.blocks['title'](template.new_context({})))==title
    response=app.test_client().get('/')
    assert '<title>In\u00edcio \u00b7 Observat\u00f3rio Ambiental</title>' in response.text
