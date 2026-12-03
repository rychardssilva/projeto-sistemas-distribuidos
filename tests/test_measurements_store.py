import csv
import io
from unittest.mock import Mock
import pytest
from common.domain import timestamp
from services.measurements import app as measurements
from services.measurements.store import InfluxStore


@pytest.fixture
def api(tmp_path, monkeypatch):
    monkeypatch.setenv('MEASUREMENTS_DB', str(tmp_path/'control.sqlite'))
    monkeypatch.setenv('MEASUREMENTS_SECRET', 'test')
    identity = Mock()
    identity.json.return_value = {'active':True,'scope':'measurements:read measurements:write','resources':['measurements'],'principal_type':'user','client_id':'test'}
    monkeypatch.setattr('common.http.requests.post', Mock(return_value=identity))
    rows = []
    class Store:
        def write(self, row):
            rows[:] = [old for old in rows if old['measurement_id'] != row['measurement_id']]+[row]
        def readings(self, start=None, end=None, site=None, measurement_id=None, **kwargs):
            return [row for row in rows if (not measurement_id or row['measurement_id']==measurement_id) and (not site or row['meta']['site_id']==site) and (not start or timestamp(row['captured_at'])>=timestamp(start)) and (not end or timestamp(row['captured_at'])<=timestamp(end))]
    monkeypatch.setattr(measurements, 'InfluxStore', Store)
    app = measurements.create_app()
    assert app.test_cli_runner().invoke(args=['seed']).exit_code==0
    client = app.test_client(); client.environ_base['HTTP_AUTHORIZATION']='Bearer test'
    return client,rows


def test_local_ingestion_idempotency_conflict_and_lookup(api):
    client,rows=api
    body=dict(site_id='estufa-01',sensor_id='bme',captured_at='2026-11-29T12:00:00Z',temperature_c=25,humidity_pct=60,pressure_hpa=1013.25,source='simulated')
    response=client.post('/readings',json=body,headers={'Idempotency-Key':'test'})
    assert response.status_code==201
    mid=response.json['measurement_id']
    assert client.post('/readings',json=body,headers={'Idempotency-Key':'test'}).status_code==200
    assert len(rows)==1
    assert client.post('/readings',json={**body,'temperature_c':26},headers={'Idempotency-Key':'test'}).status_code==409
    assert client.get('/readings/'+mid).json['measurement_id']==mid
    assert client.get('/readings/missing').status_code==404
    # Recuperação da janela entre escrita no InfluxDB e confirmação SQLite.
    from services.measurements.store import control_db
    with control_db() as db: db.execute('DELETE FROM ingestions')
    assert client.post('/readings',json=body,headers={'Idempotency-Key':'test'}).status_code==200
    assert len(rows)==1


def test_sorting_is_applied_to_all_readings_before_pagination(api):
    client,rows=api
    for number in (5,1,4,0,3,2):
        rows.append({'measurement_id':str(number),'captured_at':f'2026-11-{20+number:02d}T12:00:00Z','meta':{'site_id':'estufa-01','sensor_id':'sensor'},'source':'simulated_scenario'})
    pages=[client.get('/readings?sort=oldest&limit=3&offset='+str(offset)).json for offset in (0,3)]
    assert [[row['measurement_id'] for row in page['items']] for page in pages]==[['0','1','2'],['3','4','5']]
    assert all(page['total']==6 for page in pages)
    assert [row['measurement_id'] for row in client.get('/readings?sort=newest&limit=3').json['items']]==['5','4','3']
    assert client.get('/readings?sort=unknown').status_code==400


def test_late_reading_links_photo_and_ten_minute_boundary(api):
    client,rows=api
    url='/nearest?site_id=demonstracao&captured_at=2026-11-29T12:10:00Z'
    assert client.get(url).json['measurement'] is None
    rows.append(dict(measurement_id='real',captured_at='2026-11-29T12:00:00Z',meta={'site_id':'demonstracao','sensor_id':'sensor'},source='influxdb',temperature_c=25,humidity_pct=60,pressure_hpa=1000))
    assert client.get(url).json['measurement']['measurement_id']=='real'
    assert client.get(url.replace('12:10:00','12:10:01')).json['measurement'] is None
    assert client.get(url.replace('demonstracao','outro')).json['measurement'] is None
    assert client.get(url+'&window=601').status_code==400
    assert client.get('/readings?from=invalido').status_code==400
    assert client.get('/readings?from=2026-11-30T00:00:00Z&to=2026-11-29T00:00:00Z').status_code==400
    assert client.get('/overview').json['source']=='local_influxdb'


def test_catalog_preserves_renames_and_default_without_external_tags(api):
    client,_=api
    assert any(row['site_id']=='demonstracao' for row in client.get('/sites').json['items'])
    assert client.post('/sites',json={'site_id':'Campo 01','name':'Campo 01'}).status_code==200
    assert client.get('/sites/campo-01').json['name']=='Campo 01'
    assert client.post('/sites',json={'site_id':'campo-01','name':'Outro nome'}).status_code==200
    assert client.get('/sites/campo-01').json['name']=='Outro nome'


def test_local_write_exact_timestamp_escaping_and_failure(monkeypatch):
    monkeypatch.setenv('LOCAL_INFLUX_TOKEN','private')
    store=InfluxStore()
    call=Mock(return_value=Mock(status_code=204))
    monkeypatch.setattr('services.measurements.store.requests.post',call)
    store.write(dict(measurement_id='id',site_id='campo',sensor_id='sensor 1,a=b',captured_at='2026-11-29T12:00:00.123456Z',source='influxdb',temperature_c=25,humidity_pct=60,pressure_hpa=1013.25))
    sent=call.call_args.kwargs
    assert sent['params']['precision']=='us' and b'sensor\\ 1\\,a\\=b' in sent['data']
    assert sent['data'].endswith(b'1795953600123456')
    store.clear()
    assert 'source="simulated_scenario"' in call.call_args.kwargs['json']['predicate']
    assert 'influxdb' not in call.call_args.kwargs['json']['predicate']
    store.clear(demo_sensors=['bme280-demo-estufa-03'])
    predicate=call.call_args.kwargs['json']['predicate']
    assert 'source="simulated"' in predicate and 'sensor_id="bme280-demo-estufa-03"' in predicate
    previous=call.call_count
    store.clear(demo_sensors=[])
    assert call.call_count==previous
    from common.http import APIError
    call.return_value.status_code=401
    with pytest.raises(APIError) as error: store.readings()
    assert error.value.status==503 and 'private' not in error.value.message


def test_real_view_filters_queries_without_breaking_idempotency(tmp_path,monkeypatch):
    import json
    monkeypatch.setenv('LOCAL_INFLUX_TOKEN','private')
    config=tmp_path/'influx.json';config.write_text(json.dumps({'view':'real'}))
    monkeypatch.setenv('INFLUX_CONFIG',str(config))
    call=Mock(return_value=Mock(status_code=200,text=''))
    monkeypatch.setattr('services.measurements.store.requests.post',call)
    store=InfluxStore();assert store.readings()==[]
    assert 'r.source == "influxdb"' in call.call_args.kwargs['json']['query']
    store.readings(measurement_id='existing')
    assert 'r.source ==' not in call.call_args.kwargs['json']['query']


def test_collector_keeps_first_receipt_and_skips_identical_writes():
    row=dict(capture_id='stable',site_id='demonstracao',sensor_id='sensor',source='influxdb',captured_at='2026-11-29T12:00:00Z',temperature_c=25,humidity_pct=60,pressure_hpa=1013.25)
    old={**row,'measurement_id':'stable','meta':{'site_id':'demonstracao','sensor_id':'sensor'},'received_at':'2026-11-29T12:01:00Z'}
    store=InfluxStore();store.readings=Mock(return_value=[old]);store.write=Mock();store.request=Mock()
    assert not store.upsert_collected(row)
    store.write.assert_not_called();store.request.assert_not_called()
    assert store.upsert_collected({**row,'temperature_c':26})
    assert store.write.call_args.args[0]['received_at']==old['received_at']


def test_remapped_site_is_written_first_and_failed_delete_can_resume():
    from common.http import APIError
    row=dict(capture_id='stable',site_id='campo-02',sensor_id='sensor',source='influxdb',captured_at='2026-11-29T12:00:00Z',temperature_c=25,humidity_pct=60,pressure_hpa=1013.25)
    old={**row,'measurement_id':'stable','meta':{'site_id':'campo-01','sensor_id':'sensor'},'received_at':'2026-11-29T12:01:00Z'}
    store=InfluxStore();store.readings=Mock(return_value=[old]);store.write=Mock()
    store.request=Mock(side_effect=APIError(503,'offline','offline'))
    with pytest.raises(APIError): store.upsert_collected(row)
    store.write.assert_called_once()
    sent=store.write.call_args.args[0]
    assert sent['site_id']=='campo-02' and sent['received_at']==old['received_at']
    store.readings.return_value=[old,{**sent,'meta':{'site_id':'campo-02','sensor_id':'sensor'}}]
    store.write.reset_mock();store.request.side_effect=None
    assert store.upsert_collected(row)
    store.write.assert_not_called()
    deletion=store.request.call_args.kwargs['json']
    assert 'site_id="campo-01"' in deletion['predicate']
    assert 'site_id="campo-02"' not in deletion['predicate']
    assert (timestamp(deletion['stop'])-timestamp(deletion['start'])).total_seconds()==.000001


@pytest.mark.parametrize('content',['{','[]','null','{"view":"invalida"}'])
def test_invalid_server_configuration_returns_service_error(tmp_path,monkeypatch,content):
    from common.http import APIError
    path=tmp_path/'influx.json';path.write_text(content)
    monkeypatch.setenv('INFLUX_CONFIG',str(path))
    with pytest.raises(APIError) as error: InfluxStore().readings()
    assert error.value.status==503


@pytest.mark.parametrize('at',['1970-01-01T00:00:00Z','2199-12-31T23:59:59.999999Z'])
def test_association_accepts_the_same_date_range_as_ingestion(api,at):
    client,_=api
    row=dict(site_id='estufa-01',sensor_id='sensor',captured_at=at,temperature_c=25,humidity_pct=60,pressure_hpa=1013.25,source='simulated')
    response=client.post('/readings',json=row,headers={'Idempotency-Key':'limite-'+at})
    assert response.status_code==201
    match=client.get('/nearest',query_string={'site_id':'estufa-01','captured_at':at})
    assert match.status_code==200 and match.json['measurement']['measurement_id']==response.json['measurement_id']
    batch=client.post('/associations',json={'items':[{'image_id':'foto','site_id':'estufa-01','captured_at':at}]})
    assert batch.status_code==200 and batch.json['items']['foto']['measurement'] is not None


@pytest.mark.parametrize('csv',[
    '_time,source\n2026-11-29T12:00:00Z,influxdb\n',
    '_time,source,measurement_id,site_id,sensor_id\ninvalid,influxdb,id,local,sensor\n',
    '_time,source,measurement_id,site_id,sensor_id,temperature_c\n2026-11-29T12:00:00Z,influxdb,id,local,sensor,invalid\n'
])
def test_bad_database_response_is_not_reported_as_bad_user_input(monkeypatch,csv):
    from common.http import APIError
    monkeypatch.setenv('LOCAL_INFLUX_TOKEN','private')
    response=Mock(status_code=200,text=csv)
    monkeypatch.setattr('services.measurements.store.requests.post',Mock(return_value=response))
    with pytest.raises(APIError) as error: InfluxStore().readings()
    assert error.value.status==503
    response.close.assert_called_once()
