import json
from pathlib import Path
from unittest.mock import Mock
import pytest
from common.domain import timestamp
from integrations import sensor_collector as collector
from integrations.influxdb import parse_readings


def test_example_matches_professor_screen_and_preserves_capture_time():
    config=json.loads((Path(__file__).resolve().parents[1]/'infra/influx.example.json').read_text(encoding='utf-8'))
    assert (config['bucket'],config['measurement'])==('horticultura','measurements')
    assert config['fields']=={'temperature_c':'temperature','humidity_pct':'humidity','pressure_hpa':'pressure'}
    csv=',result,table,_time,_value,_field\n'
    for field,value in [('temperature',25),('humidity',60),('pressure',101325)]:
        csv+=f',_result,0,2026-11-30T11:00:00-03:00,{value},{field}\n'
    rows=parse_readings(csv,config)
    row=rows[0]
    assert len(rows)==1 and row['site_id']==config['default_site']
    assert row['sensor_id']==config['default_sensor'] and 'rssi' not in row
    assert timestamp(row['captured_at'])==timestamp('2026-11-30T14:00:00Z')
    assert row['pressure_hpa']==1013.25
    from common.domain import correlate
    measurement={**row,'measurement_id':row['capture_id'],'meta':{'site_id':row['site_id']}}
    photo_time=timestamp('2026-11-30T14:05:00Z')
    assert correlate([measurement],row['site_id'],photo_time)['measurement']
    assert not correlate([measurement],'outro-local',photo_time)['measurement']


@pytest.fixture
def configured(tmp_path,monkeypatch):
    config={'enabled':True,'url':'http://vps:8086','org':'grupo','bucket':'horticultura','measurement':'measurements','fields':{'temperature_c':'temperature','humidity_pct':'humidity','pressure_hpa':'pressure'},'pressure_unit':'Pa','tags':{'site':'site_id','sensor':'sensor_id'},'site_map':{},'default_site':'demonstracao','default_sensor':'sensor-demonstracao','rssi_field':'rssi','lookback_hours':1}
    path=tmp_path/'config.json'; path.write_text(json.dumps(config))
    monkeypatch.setenv('INFLUX_CONFIG',str(path))
    monkeypatch.setenv('INFLUX_TOKEN','private')
    monkeypatch.setenv('INFLUX_TOKEN_FILE',str(tmp_path/'missing-token'))
    monkeypatch.setenv('COLLECTOR_STATE',str(tmp_path/'state.json'))
    monkeypatch.setenv('MEASUREMENTS_DB',str(tmp_path/'control.sqlite'))
    return config,tmp_path


def test_no_site_no_sensor_rssi_and_partial_rows(configured):
    config,_=configured
    csv=',result,table,_time,_value,_field\n'
    for field,value in [('temperature',25),('humidity',60),('pressure',101325),('rssi',-62)]: csv+=f',_result,0,2026-11-29T12:00:00Z,{value},{field}\n'
    rows=parse_readings(csv,config)
    assert len(rows)==1 and rows[0]['site_id']=='demonstracao'
    assert rows[0]['sensor_id']=='sensor-demonstracao' and rows[0]['pressure_hpa']==1013.25 and rows[0]['rssi']==-62
    assert parse_readings(csv.replace('2026-11-29T12:00:00Z,60','2026-11-29T12:00:01Z,60'),{**config,'allow_partial':True})==[]


def test_collector_retries_without_advancing_and_disabled_is_idle(configured,monkeypatch):
    config,folder=configured
    row=dict(site_id='demonstracao',sensor_id='sensor',capture_id='stable',captured_at='2026-11-29T12:00:00Z',temperature_c=25,humidity_pct=60,pressure_hpa=1013,source='influxdb')
    def remote_query(*args):
        status=json.loads((folder/'collector-status.json').read_text())
        assert status['state']=='coletando'
        return [row]
    query=Mock(side_effect=remote_query); monkeypatch.setattr(collector,'query_readings',query)
    store=Mock(); store.upsert_collected.side_effect=RuntimeError('offline')
    now=timestamp('2026-11-29T12:30:00Z')
    with pytest.raises(RuntimeError): collector.collect_once(store,now)
    assert not (folder/'state.json').exists()
    store.upsert_collected.side_effect=None
    assert collector.collect_once(store,now)==1
    saved=json.loads((folder/'state.json').read_text())
    assert saved['cursor']==now.isoformat()
    assert store.upsert_collected.call_args.args[0]['capture_id']=='stable'
    assert store.upsert_collected.call_args.args[0]['captured_at']==row['captured_at']
    collector.collect_once(store,now)
    assert timestamp(query.call_args.args[1])==timestamp('2026-11-29T11:30:00Z')
    config['enabled']=False;(folder/'config.json').write_text(json.dumps(config))
    query.reset_mock();assert collector.collect_once(store,now)==0;query.assert_not_called()
