from unittest.mock import Mock
from services.measurements import migrate
from services.measurements.store import control_db


def test_migration_preserves_missing_pressure_and_runs_only_once(tmp_path,monkeypatch):
    monkeypatch.setenv('MEASUREMENTS_DB',str(tmp_path/'control.sqlite'))
    old=Mock();old.sites.find.return_value=[{'_id':'campo-01','name':'Nome existente'}]
    old.readings.find.return_value=[{'measurement_id':'stable','meta':{'vase_id':'campo-01','sensor_id':'legado'},'temperature_c':25,'humidity_pct':60}]
    store=Mock()
    monkeypatch.setattr(migrate,'database',lambda name:old)
    monkeypatch.setattr(migrate,'InfluxStore',lambda:store)
    migrate.main()
    written=store.write.call_args.args[0]
    assert written['measurement_id']=='stable' and written['meta']['site_id']=='campo-01'
    assert 'pressure_hpa' not in written
    with control_db() as db: db.execute("UPDATE sites SET name='Nome novo' WHERE site_id='campo-01'")
    migrate.main()
    assert store.write.call_count==1
    with control_db() as db: assert db.execute("SELECT name FROM sites WHERE site_id='campo-01'").fetchone()[0]=='Nome novo'
    old.readings.delete_many.assert_not_called()
