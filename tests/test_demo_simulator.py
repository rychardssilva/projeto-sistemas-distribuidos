from unittest.mock import Mock
import pytest
from simulator import run
from common.domain import timestamp


def test_demo_presets_use_current_time_stable_sensor_and_unique_ids():
    now=timestamp('2026-12-02T15:00:00Z')
    first=run.demo_reading('campo-01','high',0,42,now)
    second=run.demo_reading('campo-01','recovery',1,42,now)
    assert first['temperature_c']==33 and second['temperature_c']==26
    assert first['humidity_pct']==75 and first['pressure_hpa']==1025
    assert first['captured_at']==now.isoformat() and first['source']=='simulated'
    assert first['sensor_id']==second['sensor_id']=='bme280-demo-campo-01'
    assert first['capture_id']!=second['capture_id']
    assert first['capture_id']!=run.demo_reading('campo-01','high',0,43,now)['capture_id']


def test_demo_sends_actual_instants_waits_and_supports_custom_sites(monkeypatch):
    post=Mock(return_value=Mock(status_code=201));sleep=Mock()
    monkeypatch.setattr(run.requests,'post',post);monkeypatch.setattr(run.time,'sleep',sleep)
    monkeypatch.setattr(run,'service_token',lambda *args:'test')
    monkeypatch.setattr('sys.argv',['simulator','--demo','--scenario','high','--site','Campo 01','--count','2','--interval','10'])
    before=run.utcnow();run.main();after=run.utcnow()
    rows=[call.kwargs['json'] for call in post.call_args_list]
    assert [r['temperature_c'] for r in rows]==[33,34]
    assert all(r['site_id']=='campo-01' and before<=timestamp(r['captured_at'])<=after for r in rows)
    sleep.assert_called_once_with(10)


def test_demo_preview_does_not_send_or_sleep(monkeypatch):
    monkeypatch.setattr('sys.argv',['simulator','--demo','--scenario','low','--count','2','--preview'])
    monkeypatch.setattr(run,'service_token',lambda *args:pytest.fail('Preview não autentica'))
    monkeypatch.setattr(run.requests,'post',lambda *a,**k:pytest.fail('Preview não grava'))
    monkeypatch.setattr(run.time,'sleep',lambda *a:pytest.fail('Preview não espera'))
    run.main()


@pytest.mark.parametrize('args',[['--demo','--start','2026-12-02T12:00:00Z'],['--scenario','high'],['--demo','--site','../invalido']])
def test_invalid_demo_options_are_rejected(monkeypatch,args):
    monkeypatch.setattr('sys.argv',['simulator',*args])
    with pytest.raises(SystemExit) as error:run.main()
    assert error.value.code==2


def test_time_test_starts_now_and_advances_without_waiting(monkeypatch):
    now=timestamp('2026-12-02T15:00:00Z');posted=Mock(return_value=Mock(status_code=201))
    monkeypatch.setattr(run,'utcnow',lambda:now)
    monkeypatch.setattr(run,'service_token',lambda *a:'test')
    monkeypatch.setattr(run.requests,'post',posted)
    monkeypatch.setattr(run.time,'sleep',lambda *a:pytest.fail('Não deve esperar entre leituras futuras'))
    monkeypatch.setattr('sys.argv',['simulator','--time-test','--site','estufa-03','--interval','120','--count','3'])
    run.main()
    rows=[call.kwargs['json'] for call in posted.call_args_list]
    assert [(timestamp(row['captured_at'])-now).total_seconds() for row in rows]==[0,120,240]
    assert all(row['source']=='simulated_scenario' and row['site_id']=='estufa-03' for row in rows)


@pytest.mark.parametrize('extra',[['--demo'],['--realtime'],['--start','2026-12-02T12:00:00Z']])
def test_future_batch_rejects_conflicting_clocks(monkeypatch,extra):
    monkeypatch.setattr('sys.argv',['simulator','--time-test',*extra])
    with pytest.raises(SystemExit) as error:run.main()
    assert error.value.code==2


def test_time_test_rejects_next_day_before_authentication(monkeypatch):
    monkeypatch.setattr(run,'utcnow',lambda:timestamp('2026-12-03T02:59:00Z'))
    monkeypatch.setattr(run,'service_token',lambda *a:pytest.fail('Não deve gravar um lote que muda o dia'))
    monkeypatch.setattr('sys.argv',['simulator','--time-test','--count','2','--interval','120'])
    with pytest.raises(SystemExit) as error:run.main()
    assert error.value.code==2
