import copy
import csv
import io
from unittest.mock import Mock
import pytest
from integrations.influxdb import flux_query, parse_readings, query_readings, import_readings


@pytest.fixture
def config():
    return {'url': 'http://influx-test:8086', 'org': 'grupo', 'bucket': 'bme', 'measurement': 'ambiente', 'fields': {'temperature_c': 'temp', 'humidity_pct': 'humidity', 'pressure_hpa': 'pressure'}, 'pressure_unit': 'Pa', 'tags': {'site': 'station', 'sensor': 'sensor'}, 'site_map': {'externo': 'estufa-02'}}


def response_csv(values=(('temp', '25'), ('humidity', '60'), ('pressure', '101325')), site='externo', sensor='bme280-real'):
    text = io.StringIO()
    writer = csv.writer(text)
    # Uma tabela por campo, como acontece nas respostas agrupadas do InfluxDB.
    for number, (field, value) in enumerate(values):
        writer.writerow(['#datatype', 'string', 'long', 'dateTime:RFC3339', 'double', 'string', 'string', 'string'])
        writer.writerow(['', 'result', 'table', '_time', '_value', '_field', 'station', 'sensor'])
        writer.writerow(['', '_result', number, '2026-11-19T12:00:00Z', value, field, site, sensor])
        writer.writerow([])
    return text.getvalue()


def test_csv_tables_join_by_time_and_tags_and_convert_pa(config):
    rows = parse_readings(response_csv(), config)
    assert len(rows) == 1
    assert rows[0]['temperature_c'] == 25 and rows[0]['humidity_pct'] == 60
    assert rows[0]['pressure_hpa'] == 1013.25 and rows[0]['site_id'] == 'estufa-02'
    assert rows[0]['source'] == 'influxdb' and rows[0]['sensor_id'] == 'bme280-real'
    assert rows == parse_readings(response_csv(), config)
    other = copy.deepcopy(config)
    other['bucket'] = 'outro'
    assert parse_readings(response_csv(), other)[0]['capture_id'] != rows[0]['capture_id']


@pytest.mark.parametrize('data', [response_csv(values=(('temp', '25'),)), response_csv(site='desconhecido'), response_csv(sensor=''), response_csv(values=(('temp', 'nan'), ('humidity', '60'), ('pressure', '101325'))), response_csv(values=(('temp', '25'), ('humidity', '101'), ('pressure', '101325'))), response_csv(values=(('temp', '25'), ('temp', '26'), ('humidity', '60'), ('pressure', '101325')))])
def test_incomplete_unmapped_nonfinite_or_conflicting_data_is_rejected(config, data):
    with pytest.raises(ValueError):
        parse_readings(data, config)


def test_hpa_is_not_converted_twice_and_limit_is_enforced(config):
    config['pressure_unit'] = 'hPa'
    assert parse_readings(response_csv(values=(('temp', '25'), ('humidity', '60'), ('pressure', '1013.25'))), config)[0]['pressure_hpa'] == 1013.25
    with pytest.raises(ValueError):
        parse_readings(response_csv(), config, maximum=0)


def test_query_escapes_config_and_requires_valid_dates(config):
    config['bucket'] = 'bme" |> die(msg:"x")'
    query = flux_query(config, '2026-11-19T00:00:00Z', '2026-11-20T00:00:00Z')
    assert 'bme\\"' in query and 'keep(columns:' in query
    with pytest.raises(ValueError):
        flux_query(config, '2026-11-20T00:00:00Z', '2026-11-19T00:00:00Z')


def test_external_connection_only_queries_v2_and_closes_response(config, monkeypatch):
    response = Mock(status_code=200)
    response.iter_content.return_value = [response_csv().encode()]
    post = Mock(return_value=response)
    monkeypatch.setattr('integrations.influxdb.requests.post', post)
    rows = query_readings(config, '2026-11-19T00:00:00Z', '2026-11-20T00:00:00Z', 'read-token')
    assert len(rows) == 1
    assert post.call_args.args[0] == 'http://influx-test:8086/api/v2/query'
    assert post.call_args.kwargs['headers']['Authorization'] == 'Token read-token'
    assert post.call_args.kwargs['allow_redirects'] is False
    response.close.assert_called_once()
    response.status_code = 401
    with pytest.raises(ValueError, match='401'):
        query_readings(config, '2026-11-19T00:00:00Z', '2026-11-20T00:00:00Z', 'read-token')


def test_import_uses_collector_and_stable_idempotency_and_refreshes_token(config, monkeypatch):
    rows = parse_readings(response_csv(), config)
    token = Mock(return_value='oauth-token')
    post = Mock(side_effect=[Mock(status_code=401), Mock(status_code=201), Mock(status_code=200)])
    monkeypatch.setattr('integrations.influxdb.service_token', token)
    monkeypatch.setattr('integrations.influxdb.requests.post', post)
    assert import_readings(rows) == {'created': 1, 'existing': 0}
    assert import_readings(rows) == {'created': 0, 'existing': 1}
    token.assert_called_with('collector', 'measurements:write')
    assert post.call_args_list[1].kwargs['headers']['Idempotency-Key'] == post.call_args_list[2].kwargs['headers']['Idempotency-Key']


def test_import_reports_changed_source_and_empty_query_does_not_authenticate(config, monkeypatch):
    token = Mock(return_value='oauth-token')
    monkeypatch.setattr('integrations.influxdb.service_token', token)
    monkeypatch.setattr('integrations.influxdb.requests.post', Mock(return_value=Mock(status_code=409)))
    assert import_readings([]) == {'created': 0, 'existing': 0}
    token.assert_not_called()
    with pytest.raises(ValueError, match='mudou'):
        import_readings(parse_readings(response_csv(), config))
