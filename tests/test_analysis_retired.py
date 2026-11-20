from unittest.mock import Mock
from services.analysis import app as analysis


def test_retry_does_not_queue_a_retired_pipeline(monkeypatch):
    db = Mock()
    db.jobs.find_one.return_value = {'job_id': 'old', 'pipeline_version': 'scene-yolov8n-ocr-v3', 'status': 'failed', 'attempts': 1}
    monkeypatch.setattr(analysis, 'database', lambda name: db)
    monkeypatch.setenv('ANALYSIS_SECRET', 'test')
    monkeypatch.setenv('PIPELINE_VERSION', 'scene-yolov8n-target-ocr-v4')
    identity = {'active': True, 'scope': 'analysis:write', 'resources': ['analysis']}
    monkeypatch.setattr(analysis.requests, 'post', Mock(return_value=Mock(json=lambda: identity)))
    response = analysis.create_app().test_client().post('/jobs/old/retry', headers={'Authorization': 'Bearer test'})
    assert response.status_code == 409 and response.json['code'] == 'pipeline_retired'
    db.jobs.update_one.assert_not_called()
