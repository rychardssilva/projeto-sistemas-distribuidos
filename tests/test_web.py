from services.web.app import create_app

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
    assert client.get('/callback?state=wrong&code=wrong').status_code == 400
    assert client.post('/logout').status_code == 400

def test_templates_compile(tmp_path, monkeypatch):
    monkeypatch.setenv('WEB_SECRET', 'test-only')
    monkeypatch.setenv('WEB_DB', str(tmp_path/'web.sqlite'))
    app = create_app()
    for template in app.jinja_env.list_templates():
        app.jinja_env.get_template(template)
