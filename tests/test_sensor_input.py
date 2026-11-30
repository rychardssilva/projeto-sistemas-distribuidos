import copy
import json
from unittest.mock import Mock
import pytest
from integrations import sensor_input as sensor
from integrations import presentation_check as diagnostic
from common.domain import utcnow


def configuration():
    config = copy.deepcopy(sensor.DEFAULT_CONFIG)
    config['enabled'] = True
    return config


def reading(**changes):
    return dict(timestamp='2026-11-29T12:00:00Z', temperature=25.5, humidity=60, pressure=101325, **changes)


def test_default_identification_units_and_stable_identity():
    config = configuration()
    row = sensor.normalize(reading(), config, 'http')
    assert row['site_id'] == 'demonstracao' and row['sensor_id'] == 'sensor-demonstracao'
    assert row['pressure_hpa'] == 1013.25 and row['source'] == 'sensor_http'
    changed = reading(); changed['temperature'] = 26
    assert sensor.normalize(changed, config, 'http')['capture_id'] == row['capture_id']
    assert sensor.normalize(reading(), config, 'mqtt')['capture_id'] == row['capture_id']
    assert sensor.normalize(reading(sensor_id='outro'), config, 'http')['capture_id'] != row['capture_id']


@pytest.mark.parametrize('changes', [
    {'timestamp': '2026-11-29T12:00:00'}, {'timestamp': True},
    {'pressure': 1013}, {'humidity': 101}, {'temperature': float('nan')},
    {'temperature': True}, {'sensor_id': 'invalido\n'}, {'timestamp': '2201-01-01T00:00:00Z'},
])
def test_invalid_data_is_not_silently_repaired(changes):
    data = reading(); data.update(changes)
    with pytest.raises((ValueError, TypeError)): sensor.normalize(data, configuration(), 'http')


def test_configurable_fields_epoch_and_site_mapping():
    config = configuration()
    config.update(timestamp_unit='ms', timestamp_field='time', pressure_unit='hPa', site_map={'talhao': 'campo-01'},
                  fields={'temperature_c': 'temp', 'humidity_pct': 'umid', 'pressure_hpa': 'press'})
    row = sensor.normalize({'time': 1795953600000, 'temp': 25, 'umid': 60, 'press': 1013, 'site_id': 'talhao'}, config, 'mqtt')
    assert row['pressure_hpa'] == 1013 and row['site_id'] == 'campo-01'
    assert row['captured_at'] == '2026-11-29T12:00:00+00:00'


def test_batch_validates_before_any_write(tmp_path, monkeypatch):
    monkeypatch.setenv('MEASUREMENTS_DB', str(tmp_path/'control.sqlite'))
    store = Mock()
    with pytest.raises(KeyError): sensor.receive([reading(), {'timestamp': '2026-11-29T12:00:00Z'}], configuration(), 'http', store)
    store.upsert_collected.assert_not_called()
    for items in ([], [reading()] * 101):
        with pytest.raises(ValueError): sensor.receive(items, configuration(), 'http', store)
    result = sensor.receive(reading(), configuration(), 'http', store)
    assert result['accepted'] == 1 and result['changed'] == 1


def test_http_requires_separate_credential_and_enabled_mode(tmp_path, monkeypatch):
    path = tmp_path/'sensor.json'; token = tmp_path/'token'
    token.write_text('t' * 48)
    monkeypatch.setenv('SENSOR_CONFIG', str(path)); monkeypatch.setenv('SENSOR_TOKEN_FILE', str(token))
    path.write_text(json.dumps(configuration()))
    receive = Mock(return_value={'accepted': 1, 'changed': 1}); monkeypatch.setattr(sensor, 'receive', receive)
    client = sensor.create_app().test_client()
    assert client.post('/readings', json=reading()).status_code == 401
    assert client.post('/readings', json=reading(), headers={'Authorization': 'Bearer senha-do-operador'}).status_code == 401
    assert client.post('/readings', json=reading(), headers={'Authorization': 'Bearer ' + 't' * 48}).status_code == 200
    receive.assert_called_once()
    config = configuration(); config['mode'] = 'mqtt'; path.write_text(json.dumps(config))
    assert client.post('/readings', json=reading(), headers={'Authorization': 'Bearer ' + 't' * 48}).status_code == 503
    assert client.get('/readings').status_code == 405


def test_receiver_diagnostic_ignores_simulations_and_other_modes(monkeypatch):
    now = utcnow()
    row = dict(measurement_id='test', source='sensor_http', captured_at=now.isoformat(), meta={'site_id': 'demonstracao', 'sensor_id': 'sensor'}, temperature_c=25, humidity_pct=60, pressure_hpa=1013)
    store = Mock(); store.readings.return_value = [{**row, 'source': 'simulated_scenario'}, {**row, 'source': 'sensor_mqtt'}]
    monkeypatch.setattr('services.measurements.store.InfluxStore', lambda: store)
    config = configuration()
    report = diagnostic.diagnose({'view': 'real'}, '', {'phone_time': now.isoformat()}, now, sensor=config)
    assert report['connection_ready'] and not report['data_ready'] and report['status'] == 'pendente'
    store.readings.return_value.append(row)
    report = diagnostic.diagnose({'view': 'real'}, '', {'phone_time': now.isoformat()}, now, sensor=config)
    assert report['data_ready'] and report['input_mode'] == 'http'
    assert not any(check['code'] == 'credentials' for check in report['checks'])


def test_mqtt_ack_only_after_persistence(monkeypatch):
    from integrations import mqtt_sensor
    import paho.mqtt.client as mqtt
    client = Mock(); monkeypatch.setattr(mqtt, 'Client', lambda *args, **kwargs: client)
    config = configuration(); config['mode'] = 'mqtt'; config['mqtt']['host'] = 'broker'
    monkeypatch.setattr(mqtt_sensor, 'settings', lambda: {**config, 'enabled': False})
    receive = Mock(return_value={'accepted': 1}); monkeypatch.setattr(mqtt_sensor, 'receive', receive)
    mqtt_sensor.run(config)
    message = Mock(payload=json.dumps(reading()).encode(), mid=3, qos=1)
    client.on_message(client, None, message)
    client.ack.assert_called_once_with(3, 1)
    client.ack.reset_mock(); receive.side_effect = RuntimeError('storage secret')
    client.on_message(client, None, message)
    client.ack.assert_not_called(); client.disconnect.assert_called()


@pytest.mark.parametrize('mode', ['http', 'mqtt', 'influx-write'])
def test_configuration_switches_modes_without_changing_user_credentials(tmp_path, monkeypatch, mode):
    from scripts import configure_sensor as command
    directory = tmp_path/'.local'; directory.mkdir()
    (directory/'influx.json').write_text(json.dumps({'enabled': True, 'view': 'all', 'url': 'http://old'}))
    env = tmp_path/'.env'; env.write_text('AUTH_SECRET=preservar\nLOCAL_INFLUX_TOKEN=interno\n')
    monkeypatch.setattr(command, 'ROOT', tmp_path)
    monkeypatch.setattr('builtins.input', lambda prompt: 'broker' if 'Endereço do broker' in prompt else '')
    monkeypatch.setattr(command.getpass, 'getpass', lambda prompt: 'private-mqtt')
    access = {'organization': 'observatorio', 'bucket': 'entrada-sensor', 'token': 'somente-escrita'}
    monkeypatch.setattr(command.subprocess, 'run', lambda *a, **kw: Mock(returncode=0, stdout=json.dumps(access).encode()))
    monkeypatch.setattr('scripts.support.config', lambda: {'LOCAL_INFLUX_TOKEN': 'interno'})
    monkeypatch.setattr('sys.argv', ['configure_sensor', '--mode', mode, '--bind-address', '127.0.0.1', '--port', '8088'])
    command.main()
    sensor_config = json.loads((directory/'sensor.json').read_text())
    influx = json.loads((directory/'influx.json').read_text())
    assert sensor_config['enabled'] and sensor_config['mode'] == mode
    assert influx['enabled'] == (mode == 'influx-write') and influx['view'] == 'real'
    assert 'AUTH_SECRET=preservar' in env.read_text()
    if mode == 'http': assert len((directory/'sensor-token').read_text()) >= 32
    if mode == 'influx-write':
        assert influx['url'] == 'http://influxdb:8086'
        assert (directory/'influx-token').read_text() == 'interno'
    monkeypatch.setattr('sys.argv', ['configure_sensor', '--pause']); command.main()
    assert not json.loads((directory/'sensor.json').read_text())['enabled']
    assert not json.loads((directory/'influx.json').read_text())['enabled']


def test_provision_accepts_missing_bucket_404_and_creates_write_only_token(monkeypatch, tmp_path):
    from integrations import provision_sensor as provision
    responses = [
        Mock(status_code=200, content=b'x', json=lambda: {'orgs': [{'id': 'org', 'name': 'observatorio'}]}),
        Mock(status_code=404, content=b'x'),
        Mock(status_code=201, content=b'x', json=lambda: {'id': 'bucket'}),
        Mock(status_code=201, content=b'x', json=lambda: {'id': 'authorization', 'token': 'somente-escrita'}),
    ]
    session = Mock(); session.headers = {}; session.request.side_effect = responses
    monkeypatch.setattr(provision.requests, 'Session', lambda: session)
    result = provision.provision(saved_path=tmp_path/'inexistente')
    assert result['bucket_id'] == 'bucket'
    permissions = session.request.call_args_list[-1].kwargs['json']['permissions']
    assert permissions == [{'action': 'write', 'resource': {'type': 'buckets', 'id': 'bucket', 'orgID': 'org'}}]
    responses[1].raise_for_status.assert_not_called(); session.close.assert_called_once()
