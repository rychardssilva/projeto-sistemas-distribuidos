import base64
import copy
import io
import json
from email.utils import format_datetime
from unittest.mock import Mock
import pytest
import requests
from PIL import Image
from common.domain import timestamp
from integrations import presentation_check as diagnostic
from scripts import presentation_check as command, configure_vps


NOW=timestamp('2026-11-29T15:00:00Z')


def original_photo():
    image=Image.new('RGB',(160,120),'white');exif=Image.Exif()
    exif[36867]='2026:11:29 12:00:00';exif[36881]='-03:00'
    data=io.BytesIO();image.save(data,format='JPEG',exif=exif)
    return data.getvalue()


@pytest.fixture
def setup(monkeypatch):
    config={'enabled':True,'view':'real','url':'http://vps:8086','org':'grupo','bucket':'horticultura','measurement':'measurements','fields':{'temperature_c':'temperature','humidity_pct':'humidity','pressure_hpa':'pressure'},'pressure_unit':'Pa','tags':{'site':'site_id','sensor':'sensor_id'},'site_map':{},'default_site':'demonstracao','default_sensor':'sensor-demonstracao','rssi_field':'rssi'}
    payload={'photo_b64':base64.b64encode(original_photo()).decode(),'phone_time':'2026-11-29T12:00:00-03:00','phone_observed_at':NOW.isoformat()}
    state={'fields':['temperature','humidity','pressure','rssi'],'empty':False,'status':200,'pressure':'101325'}
    responses=[]
    def post(url,**kwargs):
        assert url.endswith('/api/v2/query') and kwargs['allow_redirects'] is False
        if state['status']!=200: text='private-secret-never-print'
        elif state['empty']: text=''
        elif 'keep(columns: ["_measurement"' in kwargs['data'].decode(): text=',_measurement,_field,_time\n,measurements,temperature,2026-11-29T15:00:00Z\n'
        elif 'group(columns: ["_field"])' in kwargs['data'].decode(): text=',_field,_time\n'+''.join(','+field+',2026-11-29T15:00:00Z\n' for field in state['fields'])
        else: text=',_time,_field,_value\n'+''.join(',2026-11-29T15:00:00Z,'+field+','+value+'\n' for field,value in [('temperature','25'),('humidity','60'),('pressure',state['pressure']),('rssi','-62')])
        response=Mock(status_code=state['status'],iter_content=lambda size:[text.encode()]);responses.append(response)
        return response
    monkeypatch.setattr(diagnostic.requests,'post',Mock(side_effect=post))
    monkeypatch.setattr(diagnostic.requests,'get',Mock(return_value=Mock(status_code=200,json=lambda:{'version':'2.7.12'},headers={'Date':format_datetime(NOW)})))
    monkeypatch.setattr(diagnostic,'utcnow',lambda:NOW)
    return config,payload,state,responses


def test_complete_read_only_diagnostic_without_external_tags(setup):
    config,payload,_,responses=setup
    report=diagnostic.diagnose(config,'private-secret-never-print',payload,NOW)
    assert report['status']=='ok'
    assert report['latest_reading']['pressure_hpa']==1013.25
    assert report['site_id']=='demonstracao' and report['remote_association']['delta_ms']==0
    assert report['connection_ready'] and report['data_ready'] and report['photo_valid']
    assert 'private-secret-never-print' not in json.dumps(report)
    assert 'photo_b64' not in report
    for response in responses:response.close.assert_called_once()


@pytest.mark.parametrize('status,code',[(401,'credentials'),(403,'permissions'),(404,'bucket'),(400,'query'),(503,'server')])
def test_access_failures_are_explained_without_leaking_tokens(setup,status,code):
    config,payload,state,_=setup;state['status']=status
    report=diagnostic.diagnose(config,'private-secret-never-print',payload,NOW)
    assert report['status']=='erro' and any(check['code']==code for check in report['checks'])
    assert 'private-secret-never-print' not in json.dumps(report)


def test_empty_bucket_is_pending_and_missing_field_is_error(setup):
    config,payload,state,_=setup;state['empty']=True
    report=diagnostic.diagnose(config,'private',payload,NOW)
    assert report['status']=='pendente' and report['connection_ready'] and not report['data_ready']
    state.update(empty=False,fields=['temperature','humidity'])
    report=diagnostic.diagnose(config,'private',payload,NOW)
    assert report['status']=='erro' and not report['data_ready']
    assert any('pressure' in check['message'] for check in report['checks'] if check['code']=='fields')


def test_invalid_pressure_clock_and_original_metadata_are_distinguished(setup):
    config,payload,state,_=setup
    config['pressure_unit']='hPa'
    assert diagnostic.diagnose(config,'private',payload,NOW)['status']=='erro'
    config['pressure_unit']='Pa';payload['phone_time']='2026-11-29T15:00:00-03:00'
    report=diagnostic.diagnose(config,'private',payload,NOW)
    assert report['status']=='pendente' and report['phone_delta_seconds']==10800
    data=io.BytesIO();Image.new('RGB',(100,80)).save(data,format='JPEG')
    payload['photo_b64']=base64.b64encode(data.getvalue()).decode()
    report=diagnostic.diagnose(config,'private',payload,NOW)
    assert not report['photo_valid'] and report['status']=='erro'


def test_network_error_is_not_mistaken_for_empty_sensor(setup,monkeypatch):
    config,payload,_,_=setup
    monkeypatch.setattr(diagnostic.requests,'post',Mock(side_effect=requests.ConnectionError('private-secret-never-print')))
    report=diagnostic.diagnose(config,'private',payload,NOW)
    assert report['status']=='erro' and any(check['code']=='network' for check in report['checks'])
    assert 'private-secret-never-print' not in json.dumps(report)


@pytest.mark.parametrize('version,expected',[('v2.7.12','ok'),('V2.7.12','ok'),(None,'aviso'),('3.0.0','erro')])
def test_version_prefix_or_hidden_version_is_handled(setup,monkeypatch,version,expected):
    config,payload,_,_=setup
    monkeypatch.setattr(diagnostic.requests,'get',Mock(return_value=Mock(status_code=200,json=lambda:{'version':version},headers={})))
    report=diagnostic.diagnose(config,'private',payload,NOW)
    assert next(check['status'] for check in report['checks'] if check['code']=='version')==expected


def test_preparation_activation_and_pause_preserve_credentials(tmp_path,monkeypatch,setup):
    config,_,_,_=setup
    (tmp_path/'.local').mkdir();path=tmp_path/'.local/influx.json';path.write_text(json.dumps(config))
    sensor_path=tmp_path/'.local/sensor.json';sensor_path.write_text(json.dumps({'enabled':True,'mode':'http'}))
    monkeypatch.setattr(configure_vps,'ROOT',tmp_path)
    monkeypatch.setattr('builtins.input',lambda prompt:'')
    monkeypatch.setattr(configure_vps.getpass,'getpass',lambda prompt:'private-secret-never-print')
    monkeypatch.setattr('sys.argv',['configure_vps','--prepare-only']);configure_vps.main()
    assert not json.loads(path.read_text())['enabled']
    assert not json.loads(sensor_path.read_text())['enabled']
    assert (tmp_path/'.local/influx-token').read_text()=='private-secret-never-print'
    monkeypatch.setattr('sys.argv',['configure_vps','--activate']);configure_vps.main()
    assert json.loads(path.read_text())['enabled'] and json.loads(path.read_text())['view']=='real'
    monkeypatch.setattr('sys.argv',['configure_vps','--pause']);configure_vps.main()
    assert not json.loads(path.read_text())['enabled']
    assert (tmp_path/'.local/influx-token').read_text()=='private-secret-never-print'


def test_phone_input_accepts_brazilian_or_iso_date():
    assert timestamp(command.phone_instant('29/11/2026 12:00:00'))==NOW


def test_remote_setup_accepts_field_units_and_default_site_without_starting(tmp_path,monkeypatch,setup,capsys):
    config,_,_,_=setup
    directory=tmp_path/'.local';directory.mkdir()
    path=directory/'influx.json';path.write_text(json.dumps(config))
    monkeypatch.setattr(configure_vps,'ROOT',tmp_path)
    def answer(prompt):
        for label,value in [('Nome do campo temperature_c','temperature'),('Nome do campo humidity_pct','humidity'),('Nome do campo pressure_hpa','pressure'),('Unidade da pressão','hPa'),('Local padrão','Campo 01'),('Sensor padrão','bme280')]:
            if prompt.startswith(label):return value
        return ''
    monkeypatch.setattr('builtins.input',answer)
    monkeypatch.setattr(configure_vps.getpass,'getpass',lambda prompt:'token-privado')
    monkeypatch.setattr('sys.argv',['configure_vps','--prepare-only']);configure_vps.main()
    result=json.loads(path.read_text())
    assert result['fields']=={'temperature_c':'temperature','humidity_pct':'humidity','pressure_hpa':'pressure'}
    assert result['pressure_unit']=='hPa' and result['default_site']=='campo-01' and result['default_sensor']=='bme280'
    assert not result['enabled'] and result['view']=='all'
    assert 'token-privado' not in capsys.readouterr().out


def test_switch_receive_fetch_receive_preserves_credentials(tmp_path,monkeypatch,setup):
    from scripts import configure_sensor
    config,_,_,_=setup
    directory=tmp_path/'.local';directory.mkdir()
    influx_path=directory/'influx.json';influx_path.write_text(json.dumps(config))
    env=tmp_path/'.env';env.write_text('AUTH_SECRET=preservar\n')
    monkeypatch.setattr(configure_vps,'ROOT',tmp_path)
    monkeypatch.setattr(configure_sensor,'ROOT',tmp_path)
    monkeypatch.setattr('builtins.input',lambda prompt:'')
    monkeypatch.setattr(configure_vps.getpass,'getpass',lambda prompt:'token-de-leitura-externo')
    monkeypatch.setattr('sys.argv',['configure_sensor','--mode','http']);configure_sensor.main()
    receiver_token=(directory/'sensor-token').read_text()
    assert json.loads((directory/'sensor.json').read_text())['enabled']
    assert not json.loads(influx_path.read_text())['enabled']
    monkeypatch.setattr('sys.argv',['configure_vps','--prepare-only']);configure_vps.main()
    assert not json.loads((directory/'sensor.json').read_text())['enabled']
    monkeypatch.setattr('sys.argv',['configure_vps','--activate']);configure_vps.main()
    assert json.loads(influx_path.read_text())['enabled']
    assert not json.loads((directory/'sensor.json').read_text())['enabled']
    monkeypatch.setattr('sys.argv',['configure_sensor','--mode','http']);configure_sensor.main()
    assert json.loads((directory/'sensor.json').read_text())['enabled']
    assert not json.loads(influx_path.read_text())['enabled']
    assert (directory/'sensor-token').read_text()==receiver_token
    assert (directory/'influx-token').read_text()=='token-de-leitura-externo'
    assert env.read_text()=='AUTH_SECRET=preservar\n'
    assert timestamp(command.phone_instant('2026-11-29T12:00:00-03:00'))==NOW


def test_upload_refuses_simulation_mode_and_handles_new_real_reading(setup,monkeypatch):
    config,payload,_,_=setup
    report=diagnostic.diagnose(config,'private',payload,NOW)
    blocked=copy.deepcopy(report);blocked['view']='all'
    command.test_photo_flow(blocked,original_photo(),{},0)
    assert any(check['code']=='upload' and check['status']=='pendente' for check in blocked['checks'])
    image_id='c8a72a42-815b-4833-a4aa-3e8fc445796a';job_id='ff0c3a3f-7432-41dc-98a6-3c2078460915';measurement='new-live-reading'
    session=Mock();session.headers={}
    session.post.side_effect=[Mock(status_code=201,json=lambda:{'image_id':image_id,'captured_at_source':'exif','captured_at':NOW.isoformat()}),Mock(status_code=202,json=lambda:{'job_id':job_id})]
    session.get.side_effect=[Mock(status_code=200,json=lambda:{'measurement':{'measurement_id':measurement,'source':'influxdb','meta':{'site_id':'demonstracao'}},'delta_ms':0}),Mock(status_code=200,json=lambda:{'status':'succeeded','result':{'detections':[],'ocr_executed':False,'ocr':{'normalized':''}}})]
    monkeypatch.setattr(command,'api_token',lambda env:'private-secret-never-print')
    monkeypatch.setattr(command.requests,'Session',lambda:session)
    updated=copy.deepcopy(report);updated['remote_association']['measurement_id']=measurement
    report['remote_association']['measurement_id']=None
    report['checks'].append({'code':'association','status':'pendente','message':'aguardando'})
    command.test_photo_flow(report,original_photo(),{'PUBLIC_URL':'http://127.0.0.1:8080'},0,refresh=lambda:updated)
    assert not any(check['status'] in ('pendente','erro') for check in report['checks'])
    assert report['analysis']['status']=='succeeded' and not report['analysis']['ocr_executed']
    assert report['uploaded_photo']['image_id']==image_id
    assert 'private-secret-never-print' not in json.dumps(report)
    session.close.assert_called_once()
