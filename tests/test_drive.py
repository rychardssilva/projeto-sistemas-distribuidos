import io
from datetime import timedelta
from unittest.mock import Mock
import pytest
import requests
from PIL import Image
from common.domain import utcnow
from services.media import app as media
from services.media.drive import folder_id, seal, unseal, SCOPE, TOKEN_URL
from integrations.drive_worker import Importer


@pytest.fixture
def drive(monkeypatch):
    db, cfg = Mock(), {}
    db.settings.find_one.side_effect = lambda query: dict(cfg)
    def update(query, operation, **kwargs):
        cfg.update(operation.get('$set', {}))
        for key in operation.get('$unset', {}): cfg.pop(key, None)
    db.settings.update_one.side_effect = update
    db.drive_imports.find_one.return_value = None
    db.drive_states.find_one_and_delete.return_value = None
    monkeypatch.setattr(media, 'database', lambda name: db)
    monkeypatch.setattr(media, 'storage', lambda *args: Mock())
    monkeypatch.setenv('MEDIA_SECRET', 'private-test-encryption-key')
    identity = {'active': True, 'resources': ['media'], 'scope': 'media:read media:write', 'client_id': 'web', 'principal_type': 'user', 'sub': 'operator-id'}
    token = {'refresh_token': 'private-refresh-token', 'scope': SCOPE}
    def post(url, **kwargs):
        if url.endswith('/oauth/introspect'): return Mock(json=lambda: identity)
        if url == TOKEN_URL: return Mock(ok=True, json=lambda: token)
        raise AssertionError('Chamada externa inesperada')
    monkeypatch.setattr('requests.post', post)
    return media.create_app().test_client(), db, cfg, identity, token


HEADERS = {'Authorization': 'Bearer test'}
GOOGLE_CLIENT = {'web': {'client_id': 'test.apps.googleusercontent.com', 'client_secret': 'private-google-secret'}}


def test_folder_urls_validate_host_and_cannot_inject_queries():
    assert folder_id('https://drive.google.com/drive/folders/abc_123-xyz?usp=sharing') == 'abc_123-xyz'
    assert folder_id('abc_123-xyz') == 'abc_123-xyz'
    for value in ("x' or true", 'https://evil.test/drive/folders/abc_123', 'https://drive.google.com/file/d/abc123', '../etc/passwd'):
        with pytest.raises(ValueError): folder_id(value)


def test_credentials_are_encrypted_and_never_returned(drive):
    client, db, cfg, identity, _ = drive
    response = client.post('/drive/config', headers=HEADERS, json={'oauth_client': GOOGLE_CLIENT})
    assert response.status_code == 200 and response.json['configured']
    assert cfg['client_secret'] != 'private-google-secret'
    assert unseal(cfg['client_secret']) == 'private-google-secret'
    cfg['refresh_token'] = seal('private-refresh-token')
    public = client.get('/drive/config', headers=HEADERS)
    assert public.json['connected'] and 'private' not in public.text and 'client_secret' not in public.text and 'refresh_token' not in public.text
    identity.update(principal_type='client', client_id='drive-importer')
    assert client.get('/drive/config', headers=HEADERS).status_code == 403


def test_reader_cannot_configure_and_operator_cannot_read_worker_secrets(drive):
    client, _, cfg, identity, _ = drive
    assert client.get('/drive/worker/config', headers=HEADERS).status_code == 403
    identity['scope'] = 'media:read'
    assert client.get('/drive/config', headers=HEADERS).status_code == 403
    assert client.post('/drive/config', headers=HEADERS, json={'enabled': True}).status_code == 403
    assert not cfg


def test_enable_requires_connected_folder_and_site_and_disconnect_preserves_photos(drive):
    client, db, cfg, _, _ = drive
    assert client.post('/drive/config', headers=HEADERS, json={'enabled': True}).status_code == 400
    client.post('/drive/config', headers=HEADERS, json={'oauth_client': GOOGLE_CLIENT})
    cfg['refresh_token'] = seal('refresh')
    response = client.post('/drive/config', headers=HEADERS, json={'folder': 'folder-12345', 'site_id': 'estufa-01', 'enabled': True})
    assert response.status_code == 200 and response.json['enabled']
    response = client.post('/drive/disconnect', headers=HEADERS)
    assert not response.json['enabled'] and not response.json['connected']
    db.images.delete_many.assert_not_called()
    db.drive_imports.delete_many.assert_not_called()


def test_google_callback_binds_operator_client_and_single_use_state(drive):
    client, db, cfg, identity, token = drive
    client.post('/drive/config', headers=HEADERS, json={'oauth_client': GOOGLE_CLIENT})
    auth = client.post('/drive/authorize', headers=HEADERS)
    assert auth.status_code == 200 and 'code_challenge_method=S256' in auth.json['url'] and 'access_type=offline' in auth.json['url']
    pending = db.drive_states.insert_one.call_args.args[0]
    assert pending['user_id'] == identity['sub'] and pending['client_id'] == cfg['client_id']
    assert client.post('/drive/callback', headers=HEADERS, json={'state': 'wrong', 'code': 'code'}).status_code == 400
    db.drive_states.find_one_and_delete.return_value = pending
    response = client.post('/drive/callback', headers=HEADERS, json={'state': 'valid', 'code': 'code'})
    assert response.status_code == 200 and response.json['connected']
    assert unseal(cfg['refresh_token']) == token['refresh_token']
    query = db.drive_states.find_one_and_delete.call_args.args[0]
    assert query['user_id'] == identity['sub'] and '$gt' in query['expires_at']
    db.drive_states.find_one_and_delete.return_value = None
    assert client.post('/drive/callback', headers=HEADERS, json={'state': 'valid', 'code': 'code'}).status_code == 400


def test_imported_file_is_not_claimed_again_and_config_changes_block_claim(drive):
    client, db, cfg, identity, _ = drive
    cfg.update(enabled=True, folder_id='folder-123', site_id='estufa-01')
    identity.update(client_id='drive-importer', principal_type='client')
    body = {'file_id': 'file-1234', 'folder_id': 'folder-123', 'site_id': 'estufa-01'}
    db.drive_imports.find_one.return_value = {'status': 'imported', 'attempts': 1}
    assert client.post('/drive/worker/claim', headers=HEADERS, json=body).json == {'claimed': False}
    db.drive_imports.find_one_and_update.assert_not_called()
    cfg['site_id'] = 'estufa-02'
    assert client.post('/drive/worker/claim', headers=HEADERS, json=body).status_code == 409


def original_jpeg():
    buffer = io.BytesIO()
    exif = Image.Exif()
    exif[34665] = {36867: '2026:11:21 14:15:16', 36881: '-03:00'}
    Image.new('RGB', (80, 60), 'white').save(buffer, format='JPEG', exif=exif)
    return buffer.getvalue()


def test_worker_preserves_original_bytes_idempotency_and_schedules_analysis(monkeypatch):
    importer, calls = Importer(), []
    original = original_jpeg()
    def api(path, method='GET', **kwargs):
        calls.append((path, kwargs))
        if path.endswith('/claim'): return Mock(json=lambda: {'claimed': True, 'lease': 'lease', 'site_id': 'local-real'})
        if path == '/images':
            assert kwargs['files']['image'][1].read() == original
            assert kwargs['data']['site_id'] == 'local-real' and 'captured_at' not in kwargs['data']
            assert kwargs['headers']['Idempotency-Key'] == 'drive-file-123'
            return Mock(json=lambda: {'image_id': 'image-uuid'})
        return Mock()
    monkeypatch.setattr(importer, 'api', api)
    monkeypatch.setattr(importer, 'download', lambda *args: original)
    importer.process({'id': 'file-123', 'name': 'foto.jpg'}, {'site_id': 'estufa-01', 'folder_id': 'folder-123'}, 'google-token')
    assert any(path == '/jobs' for path, _ in calls)
    result = calls[-1][1]['json']
    assert result['status'] == 'imported' and result['image_id'] == 'image-uuid'


def test_worker_does_not_invent_exif_for_screenshots(monkeypatch):
    importer, calls = Importer(), []
    image = io.BytesIO(); Image.new('RGB', (20, 20)).save(image, format='PNG')
    def api(path, method='GET', **kwargs):
        calls.append((path, kwargs))
        return Mock(json=lambda: {'claimed': True, 'lease': 'lease'})
    monkeypatch.setattr(importer, 'api', api)
    monkeypatch.setattr(importer, 'download', lambda *args: image.getvalue())
    importer.process({'id': 'file-123'}, {'site_id': 'estufa-01', 'folder_id': 'folder-123'}, 'token')
    assert not any(path in ('/images', '/jobs') for path, _ in calls)
    assert calls[-1][1]['json']['error'] == 'capture_metadata_missing'


def test_download_closes_response_and_bounds_size(monkeypatch):
    response = Mock(ok=True)
    response.iter_content.return_value = [b'x'*1024, b'y'*1024]
    monkeypatch.setattr('integrations.drive_worker.MAX_BYTES', 1500)
    monkeypatch.setattr('requests.get', Mock(return_value=response))
    with pytest.raises(ValueError, match='image_too_large'): Importer().download('file-id', 'token')
    response.close.assert_called_once()


def test_auth_refresh_keeps_upload_idempotency_key_and_rewinds_bytes(monkeypatch):
    calls = []
    stream = io.BytesIO(b'original')
    def request(method, url, **kwargs):
        calls.append((dict(kwargs['headers']), stream.read()))
        return Mock(status_code=401 if len(calls) == 1 else 201)
    monkeypatch.setattr('integrations.drive_worker.service_token', Mock(return_value='service-token'))
    monkeypatch.setattr('requests.request', request)
    Importer().api('/images', 'POST', headers={'Idempotency-Key': 'stable'}, files={'image': ('foto.jpg', stream)})
    assert [headers['Idempotency-Key'] for headers, _ in calls] == ['stable', 'stable']
    assert [data for _, data in calls] == [b'original', b'original']


def test_drive_upload_reuses_identical_photo_instead_of_saving_again(drive):
    client, db, _, identity, _ = drive
    identity.update(client_id='drive-importer', principal_type='client')
    existing = {'image_id': 'existing-image', 'status': 'ready'}
    db.images.find_one.return_value = existing
    response = client.post('/images', headers={**HEADERS, 'Idempotency-Key': 'drive-file-copy'}, data={'site_id': 'estufa-01', 'source': 'own_photo', 'image': (io.BytesIO(original_jpeg()), 'original.jpg')})
    assert response.status_code == 200 and response.json['image_id'] == 'existing-image'
    db.images.insert_one.assert_not_called()
    query = db.images.find_one.call_args.args[0]
    assert query['site_id'] == 'estufa-01' and query['status'] == 'ready' and len(query['sha256']) == 64


def test_invalid_config_payloads_are_rejected_without_changing_settings(drive):
    client, _, cfg, _, _ = drive
    for body in ([], {'oauth_client': {}}, {'oauth_client': {'web': []}}, {'folder': 42}, {'site_id': '../health/live'}):
        assert client.post('/drive/config', headers=HEADERS, json=body).status_code == 400
    assert not cfg
