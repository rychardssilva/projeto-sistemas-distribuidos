import uuid
from collections import Counter
from datetime import datetime
import pytest
from common.domain import timestamp
from simulator.run import scenario_capture, main, weekly_readings, LOCAL_ZONE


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
    rows = list(weekly_readings(seed=42, now=now))
    assert len(rows) == 10
    counts = Counter(r['site_id'] for r in rows)
    assert 2 <= len(counts) <= 5 and min(counts.values()) >= 2
    assert set(counts) <= {f'estufa-{n:02d}' for n in range(1, 6)}
    dates = [datetime.fromisoformat(r['captured_at']) for r in rows]
    assert all(16 <= date.day <= 22 and date.month == 11 and date.year == 2026 for date in dates)
    assert all(date.utcoffset().total_seconds() == -10800 for date in dates)
    assert all(16.5 <= r['temperature_c'] <= 33.5 and 35 <= r['humidity_pct'] <= 90 and 995 <= r['pressure_hpa'] <= 1025 for r in rows)
    assert len({r['capture_id'] for r in rows}) == 10
    assert rows == list(weekly_readings(seed=42, now=now))
    assert {r['capture_id'] for r in rows}.isdisjoint(r['capture_id'] for r in weekly_readings(now=timestamp('2026-11-23T12:00:00-03:00')))


def test_week_uses_sao_paulo_calendar_and_can_fix_site():
    rows = list(weekly_readings(site='estufa-02', now=timestamp('2026-11-16T01:00:00+00:00')))
    assert {r['site_id'] for r in rows} == {'estufa-02'}
    assert all(9 <= timestamp(r['captured_at']).astimezone(LOCAL_ZONE).day <= 15 for r in rows)


def test_default_runs_generate_distinct_values_times_and_capture_ids():
    now = timestamp('2026-11-23T12:00:00-03:00')
    first, second = list(weekly_readings(now=now)), list(weekly_readings(now=now))
    assert first != second
    assert {r['capture_id'] for r in first}.isdisjoint(r['capture_id'] for r in second)
    assert [r['captured_at'] for r in first] != [r['captured_at'] for r in second]
    assert [r['temperature_c'] for r in first] != [r['temperature_c'] for r in second]


def test_random_scenarios_cover_five_locations_and_have_connected_chart_points():
    seen = set()
    for seed in range(40):
        rows = list(weekly_readings(seed=seed, now=timestamp('2026-11-23T12:00:00-03:00')))
        for site in {row['site_id'] for row in rows}:
            seen.add(site)
            dates = sorted(timestamp(row['captured_at']) for row in rows if row['site_id'] == site)
            assert len(dates) >= 2
            assert all(60 <= (b-a).total_seconds() <= 900 for a, b in zip(dates, dates[1:]))
    assert seen == {f'estufa-{n:02d}' for n in range(1, 6)}


@pytest.mark.parametrize('count', [1, 2, 3, 4, 10, 25])
def test_count_and_calendar_across_year_boundary(count):
    rows = list(weekly_readings(count=count, seed=73, now=timestamp('2027-01-01T12:00:00-03:00')))
    assert len(rows) == count
    assert all('2026-12-28' <= row['captured_at'][:10] <= '2027-01-03' for row in rows)


def test_default_command_sends_ten_readings_and_preview_is_read_only(monkeypatch):
    from unittest.mock import Mock
    posted = Mock(return_value=Mock(status_code=201))
    monkeypatch.setattr('sys.argv', ['simulator'])
    monkeypatch.setattr('simulator.run.service_token', lambda *args: 'test')
    monkeypatch.setattr('simulator.run.requests.post', posted)
    main()
    assert posted.call_count == 10
    rows = [call.kwargs['json'] for call in posted.call_args_list]
    assert 2 <= len({row['site_id'] for row in rows}) <= 5
    posted.reset_mock()
    main()
    assert {row['capture_id'] for row in rows}.isdisjoint(call.kwargs['json']['capture_id'] for call in posted.call_args_list)
    monkeypatch.setattr('sys.argv', ['simulator', '--preview'])
    monkeypatch.setattr('simulator.run.service_token', lambda *args: pytest.fail('Prévia não deve autenticar'))
    posted.reset_mock()
    main()
    posted.assert_not_called()
