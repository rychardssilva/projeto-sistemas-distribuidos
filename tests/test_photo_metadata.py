import io
from unittest.mock import Mock
import pytest
from PIL import Image
from common.photo_metadata import camera_capture
from services.media import app as media


def camera_jpeg(date='2026:11:20 13:14:15', offset='-03:00'):
    image = Image.new('RGB', (120, 80), 'white')
    exif = Image.Exif()
    values = {36867: date}
    if offset is not None: values[36881] = offset
    exif[34665] = values
    data = io.BytesIO()
    image.save(data, format='JPEG', exif=exif)
    return data.getvalue()


def test_capture_uses_original_exif_and_local_default_when_offset_missing():
    for offset in ('-03:00', None):
        result = camera_capture(camera_jpeg(offset=offset))
        assert result['captured_at'].isoformat() == '2026-11-20T16:14:15+00:00'
        assert result['captured_at_source'] == 'exif'
    assert camera_capture(camera_jpeg(offset='+00:00'))['captured_at'].hour == 13


def test_missing_and_invalid_exif_are_not_replaced_by_upload_time():
    data = io.BytesIO()
    Image.new('RGB', (10, 10)).save(data, format='PNG')
    assert camera_capture(data.getvalue()) is None
    with pytest.raises(ValueError): camera_capture(camera_jpeg(date='invalida'))
    with pytest.raises(ValueError): camera_capture(camera_jpeg(offset='+99:00'))


def test_media_own_photo_requires_exif_and_manual_date_cannot_override_it(monkeypatch):
    db, storage = Mock(), Mock()
    db.images.find_one.return_value = None
    monkeypatch.setattr(media, 'database', lambda name: db)
    monkeypatch.setattr(media, 'storage', lambda *args: storage)
    monkeypatch.setenv('MEDIA_SECRET', 'test')
    identity = {'active': True, 'resources': ['media'], 'scope': 'media:write', 'client_id': 'web'}
    monkeypatch.setattr(media.requests, 'post', Mock(return_value=Mock(json=lambda: identity)))
    client = media.create_app().test_client()
    fields = {'site_id': 'estufa-01', 'source': 'own_photo', 'captured_at': '2000-01-01T00:00:00Z'}
    r = client.post('/images', headers={'Authorization': 'Bearer test', 'Idempotency-Key': 'own'}, data={**fields, 'image': (io.BytesIO(camera_jpeg()), 'original.jpg')})
    assert r.status_code == 201
    assert r.json['captured_at'].startswith('2026-11-20T16:14:15') and r.json['captured_at_source'] == 'exif'
    png = io.BytesIO()
    Image.new('RGB', (10, 10)).save(png, format='PNG')
    r = client.post('/images', headers={'Authorization': 'Bearer test', 'Idempotency-Key': 'missing'}, data={**fields, 'image': (io.BytesIO(png.getvalue()), 'screenshot.png')})
    assert r.status_code == 400 and r.json['code'] == 'capture_metadata_missing'
    r = client.post('/images', headers={'Authorization': 'Bearer test', 'Idempotency-Key': 'scenario'}, data={**fields, 'source': 'synthetic_fixture', 'image': (io.BytesIO(png.getvalue()), 'fixture.png')})
    assert r.status_code == 201 and r.json['captured_at_source'] == 'manual_scenario'
