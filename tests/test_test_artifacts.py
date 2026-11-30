import pytest
from scripts import test_artifacts as artifacts


@pytest.mark.parametrize('sensor,source,at,expected', [
    ('smoke','simulated_scenario','2026-11-14T15:00:00Z',True),
    ('teste-bme280','simulated_scenario','2026-11-16T15:00:00Z',True),
    ('teste-bme280','sensor_http','2026-11-16T15:00:00Z',False),
    ('bme280-simulado-01','simulated_scenario','2026-11-14T15:00:00Z',True),
    ('bme280-simulado-01','simulated','2026-11-29T15:00:00Z',False),
    ('bme280-simulado-estufa-01','simulated_scenario','2026-11-29T15:00:00Z',False),
])
def test_cleanup_recognizes_automated_fixtures_and_preserves_real_or_user_data(sensor,source,at,expected):
    assert artifacts.is_test_reading({'source':source,'captured_at':at,'meta':{'sensor_id':sensor}}) is expected


def test_cleanup_runs_after_failure_and_preserves_baseline(monkeypatch):
    before={'readings':{'old':{}},'users':{'old':'teste.antigo'}}
    monkeypatch.setattr(artifacts,'snapshot',lambda:before)
    seen=[];monkeypatch.setattr(artifacts,'purge',lambda baseline:seen.append(baseline) or {'removed_readings':1,'removed_users':0})
    @artifacts.clean_test_data
    def failing():raise ValueError('falha de teste')
    with pytest.raises(ValueError):failing()
    assert seen==[before]


def test_purge_never_removes_records_that_existed_before_the_test(monkeypatch):
    baseline={'readings':{'old':{}},'users':{'old-user':'teste.anterior'}}
    current={'readings':{'old':{},'new':{'measurement_id':'new','captured_at':'2026-11-14T15:00:00Z'}},'users':{'old-user':'teste.anterior','new-user':'teste.cadastro.novo'}}
    monkeypatch.setattr(artifacts,'snapshot',lambda:current)
    programs=[]
    monkeypatch.setattr(artifacts,'execute',lambda service,program:programs.append(program) or 1)
    assert artifacts.purge(baseline)=={'removed_readings':1,'removed_users':1,'removed_photos':0}
    assert "'measurement_id': 'new'" in programs[0] and "'old'" not in programs[0]
    assert 'new-user' in programs[1] and 'old-user' not in programs[1]


def test_photo_cleanup_preserves_existing_photos_and_uses_coordinated_api(monkeypatch):
    from unittest.mock import Mock
    baseline={'readings':{},'users':{},'photos':{'existing':{}}}
    monkeypatch.setattr(artifacts,'snapshot',lambda:{'readings':{},'users':{},'photos':{'existing':{},'new-fixture':{}}})
    monkeypatch.setattr(artifacts,'execute',lambda *args:0)
    monkeypatch.setattr('scripts.support.config',lambda:{'PUBLIC_URL':'http://localhost:8080'})
    monkeypatch.setattr('scripts.support.api_token',lambda env:'private')
    delete=Mock(return_value=Mock(status_code=204));monkeypatch.setattr(artifacts.requests,'delete',delete)
    assert artifacts.purge(baseline)['removed_photos']==1
    delete.assert_called_once()
    assert delete.call_args.args[0].endswith('/images/new-fixture')
