from unittest.mock import Mock
import requests
import pytest
from services.media import app as media


@pytest.fixture
def photo_api(monkeypatch):
    doc = {'_id': 'key', 'image_id': 'photo', 'status': 'ready', 'object_key': 'images/photo', 'fingerprint': 'hash'}
    images = Mock()
    images.find_one.side_effect = lambda query: dict(doc) if doc and not (query.get('status') and doc['status'] == 'deleted') else None
    images.update_one.side_effect = lambda query, update: doc.update(update['$set'])
    def replace(query, value):
        doc.clear()
        doc.update(value)
    images.replace_one.side_effect = replace
    db, s3 = Mock(), Mock()
    db.images = images
    monkeypatch.setattr(media, 'database', lambda name: db)
    monkeypatch.setattr(media, 'storage', lambda *args: s3)
    monkeypatch.setenv('MEDIA_SECRET', 'test')
    identity = {'active': True, 'resources': ['media', 'analysis'], 'scope': 'media:read media:write analysis:write'}
    monkeypatch.setattr(requests, 'post', Mock(return_value=Mock(json=lambda: identity)))
    delete = Mock(return_value=Mock(status_code=204))
    monkeypatch.setattr(requests, 'delete', delete)
    return media.create_app().test_client(), doc, s3, delete, identity


def test_delete_requires_operator_and_both_scopes(photo_api):
    client, doc, s3, delete, identity = photo_api
    assert client.delete('/images/photo').status_code == 401
    identity['scope'] = 'media:read'
    assert client.delete('/images/photo', headers={'Authorization': 'Bearer test'}).status_code == 403
    identity['scope'] = 'media:write'
    assert client.delete('/images/photo', headers={'Authorization': 'Bearer test'}).status_code == 403
    assert doc['status'] == 'ready'
    s3.delete_object.assert_not_called()
    delete.assert_not_called()


def test_delete_removes_object_and_metadata_and_is_repeatable(photo_api):
    client, doc, s3, delete, identity = photo_api
    headers = {'Authorization': 'Bearer test'}
    assert client.delete('/images/photo', headers=headers).status_code == 204
    s3.delete_object.assert_called_once_with(Bucket='photos', Key='images/photo')
    assert doc['status'] == 'deleted' and 'object_key' not in doc
    assert client.get('/images/photo', headers=headers).status_code == 404
    assert client.get('/images/photo/content', headers=headers).status_code == 404
    assert client.delete('/images/photo', headers=headers).status_code == 204
    assert delete.call_count == 1


def test_failed_dependency_preserves_object_and_allows_retry(photo_api):
    client, doc, s3, delete, identity = photo_api
    headers = {'Authorization': 'Bearer test'}
    delete.return_value.status_code = 503
    assert client.delete('/images/photo', headers=headers).status_code == 503
    assert doc['status'] == 'deleting'
    s3.delete_object.assert_not_called()
    delete.return_value.status_code = 204
    s3.delete_object.side_effect = media.BotoCoreError()
    assert client.delete('/images/photo', headers=headers).status_code == 503
    assert doc['status'] == 'deleting'
    s3.delete_object.side_effect = None
    assert client.delete('/images/photo', headers=headers).status_code == 204
    assert doc['status'] == 'deleted'
