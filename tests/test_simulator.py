import uuid
import pytest
from common.domain import timestamp
from simulator.run import scenario_capture, main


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
