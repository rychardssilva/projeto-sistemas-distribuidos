import uuid
from datetime import datetime
import pytest
from common.domain import timestamp
from simulator.run import scenario_capture, main, weekly_readings


def test_scenario_interval_keeps_default_and_separates_other_cadences():
    at=timestamp('2026-11-14T15:00:00-03:00')
    expected=str(uuid.uuid5(uuid.NAMESPACE_URL, f'bme280-v3/42/estufa-01/{at.isoformat()}'))
    assert scenario_capture(42,'estufa-01',at,10)==expected
    assert scenario_capture(42,'estufa-01',at,20)!=expected
    assert scenario_capture(42,'estufa-01',at,20)==scenario_capture(42,'estufa-01',at,20.0)
    assert scenario_capture(42,'estufa-01',at,20)!=scenario_capture(42,'estufa-01',at,20.000001)


@pytest.mark.parametrize('arguments', [['--count','0'],['--count','-1'],['--interval','0'],['--interval','-2'],['--interval','nan'],['--interval','inf']])
def test_invalid_simulation_options_fail_before_network(monkeypatch, arguments):
    monkeypatch.setattr('sys.argv',['simulator',*arguments])
    monkeypatch.setattr('simulator.run.service_token',lambda *args: pytest.fail('Não deveria acessar a rede'))
    with pytest.raises(SystemExit) as error:
        main()
    assert error.value.code==2


def test_weekly_scenario_varies_dates_sites_and_values():
    now = timestamp('2026-11-17T12:00:00-03:00')
    rows = list(weekly_readings(now=now))
    assert len(rows) == 10
    assert {r['site_id'] for r in rows} == {'estufa-01', 'estufa-02', 'estufa-03'}
    dates = [datetime.fromisoformat(r['captured_at']) for r in rows]
    assert {date.day for date in dates} == set(range(16, 23))
    assert all(date.utcoffset().total_seconds() == -10800 for date in dates)
    assert len({date.hour for date in dates}) >= 7
    assert max(r['temperature_c'] for r in rows)-min(r['temperature_c'] for r in rows) > 8
    assert max(r['humidity_pct'] for r in rows)-min(r['humidity_pct'] for r in rows) > 12
    assert max(r['pressure_hpa'] for r in rows)-min(r['pressure_hpa'] for r in rows) > 10
    assert len({r['capture_id'] for r in rows}) == 10
    assert rows == list(weekly_readings(now=now))
    assert {r['capture_id'] for r in rows}.isdisjoint(r['capture_id'] for r in weekly_readings(now=timestamp('2026-11-23T12:00:00-03:00')))


def test_week_uses_sao_paulo_calendar_and_can_fix_site():
    rows = list(weekly_readings(site='estufa-02', now=timestamp('2026-11-16T01:00:00+00:00')))
    assert {r['site_id'] for r in rows} == {'estufa-02'}
    assert {timestamp(r['captured_at']).day for r in rows} == set(range(9, 16))


def test_default_command_sends_ten_readings_and_preview_is_read_only(monkeypatch):
    from unittest.mock import Mock
    posted = Mock(return_value=Mock(status_code=201))
    monkeypatch.setattr('sys.argv', ['simulator'])
    monkeypatch.setattr('simulator.run.service_token', lambda *args: 'test')
    monkeypatch.setattr('simulator.run.requests.post', posted)
    main()
    assert posted.call_count == 10
    rows = [call.kwargs['json'] for call in posted.call_args_list]
    assert len({row['site_id'] for row in rows}) == 3
    monkeypatch.setattr('sys.argv', ['simulator', '--preview'])
    monkeypatch.setattr('simulator.run.service_token', lambda *args: pytest.fail('Prévia não deve autenticar'))
    posted.reset_mock()
    main()
    posted.assert_not_called()
