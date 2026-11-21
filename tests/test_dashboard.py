from datetime import timedelta
from common.dashboard import overview
from common.domain import timestamp


def row(n, site='local-real', sensor='bme', temperature=None):
    return {'measurement_id': str(n), 'captured_at': timestamp('2026-11-21T10:00:00Z')+timedelta(minutes=n*10), 'meta': {'site_id': site, 'sensor_id': sensor}, 'temperature_c': n if temperature is None else temperature, 'humidity_pct': 50, 'pressure_hpa': 1013}


def test_dashboard_separates_sites_sensors_and_computes_full_period_statistics():
    data = overview([row(2), row(0), row(1, sensor='bme-2'), row(3, site='outro-local')])
    assert data['total'] == 4 and data['latest']['measurement_id'] == '3'
    assert data['metrics']['temperature_c'] == {'min': 0, 'max': 3, 'mean': 1.5}
    assert len(data['series']) == 9
    assert all(len({(s['site_id'], s['sensor_id'])}) == 1 for s in data['series'])
    assert next(s for s in data['series'] if s['site_id'] == 'local-real' and s['sensor_id'] == 'bme' and s['field'] == 'temperature_c')['points'][0]['v'] == 0


def test_sampling_keeps_spike_and_does_not_bridge_missing_intervals():
    data = overview([row(n, temperature=85 if n == 287 else 25) for n in range(2000)], maximum=100)
    series = next(s for s in data['series'] if s['field'] == 'temperature_c')
    assert len(series['points']) <= 104 and max(p['v'] for p in series['points']) == 85
    separated = overview([row(0), row(1), row(10)])['series'][0]['points']
    assert separated[0]['segment'] == separated[1]['segment'] != separated[2]['segment']
    assert overview([])['latest'] is None
