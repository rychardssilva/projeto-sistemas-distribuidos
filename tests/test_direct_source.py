from unittest.mock import Mock
import json
import pytest
from common.domain import timestamp
from common.http import APIError
from services.measurements import source, app as measurements


def test_external_readings_are_normalized_filtered_sorted_and_not_stored(tmp_path, monkeypatch):
    config = tmp_path/'influx.json'
    config.write_text('{}')
    monkeypatch.setenv('INFLUX_CONFIG', str(config))
    monkeypatch.setenv('INFLUX_TOKEN', 'private-test')
    def row(site, at, identity):
        return {'site_id': site, 'sensor_id': 'bme', 'captured_at': at, 'capture_id': identity, 'source': 'influxdb'}
    query = Mock(return_value=[row('estufa-01', '2026-11-21T10:00:00Z', 'a'), row('estufa-02', '2026-11-21T10:10:00Z', 'b'), row('estufa-01', '2026-11-21T10:20:00Z', 'c')])
    monkeypatch.setattr(source, 'query_readings', query)
    rows = source.external_readings('2026-11-21T10:00:00Z', '2026-11-21T10:10:00Z', 'estufa-01')
    assert [r['measurement_id'] for r in rows] == ['a']
    assert rows[0]['meta'] == {'site_id': 'estufa-01', 'sensor_id': 'bme'}
    assert timestamp(query.call_args.args[2]) > timestamp('2026-11-21T10:10:00Z')


def test_missing_external_config_is_unavailable_without_fallback(tmp_path, monkeypatch):
    monkeypatch.setenv('INFLUX_CONFIG', str(tmp_path/'missing.json'))
    with pytest.raises(APIError) as exc:
        source.external_readings()
    assert exc.value.status == 503


def test_api_queries_directly_and_rejects_ingestion(monkeypatch):
    db = Mock()
    monkeypatch.setattr(measurements, 'database', lambda name: db)
    monkeypatch.setenv('MEASUREMENTS_SOURCE', 'influxdb')
    monkeypatch.setenv('MEASUREMENTS_SECRET', 'test')
    identity = Mock()
    identity.json.return_value = {'active': True, 'scope': 'measurements:read measurements:write', 'resources': ['measurements']}
    monkeypatch.setattr('common.http.requests.post', Mock(return_value=identity))
    at = timestamp('2026-11-21T10:00:00Z')
    rows = [{'measurement_id': 'external', 'captured_at': at.isoformat(), 'meta': {'site_id': 'estufa-01'}}]
    query = Mock(return_value=rows)
    monkeypatch.setattr(measurements, 'external_readings', query)
    client = measurements.create_app().test_client()
    headers = {'Authorization': 'Bearer test'}
    result = client.get('/readings?limit=1', headers=headers)
    assert result.status_code == 200 and result.json['items'] == rows
    assert client.post('/readings', json={}, headers=headers).status_code == 403
    assert client.get('/readings?from=invalido', headers=headers).status_code == 400
    result = client.get('/nearest?site_id=estufa-01&captured_at=2026-11-21T10:10:00Z', headers=headers)
    assert result.status_code == 200 and result.json['measurement']['measurement_id'] == 'external'
    assert result.json['window_seconds'] == 600 and result.json['delta_ms'] == -600000
    assert client.get('/nearest?site_id=estufa-01&captured_at=2026-11-21T10:10:00Z&window=601', headers=headers).status_code == 400
    db.readings.insert_one.assert_not_called()
    db.readings.find.assert_not_called()


def test_s3_config_separates_read_write_and_preserves_secrets(tmp_path, monkeypatch):
    from scripts import configure
    monkeypatch.setattr(configure, 'ROOT', tmp_path)
    values = {prefix+suffix: prefix+suffix for prefix in ('S3', 'S3_READ', 'S3_WRITE') for suffix in ('_ACCESS_KEY', '_SECRET_KEY')}
    configure.storage_config(values)
    identities = json.loads((tmp_path/'.local/s3.json').read_text())['identities']
    assert identities[1]['actions'] == ['Read:photos', 'List:photos']
    assert identities[2]['actions'] == ['Write:photos']
    assert len({entry['credentials'][0]['accessKey'] for entry in identities}) == 3
