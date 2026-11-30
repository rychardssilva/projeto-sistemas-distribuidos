from unittest.mock import Mock
import pytest
from scripts import bootstrap


@pytest.mark.parametrize('legacy',[False,True])
def test_current_install_does_not_require_legacy_migration(monkeypatch,legacy):
    run=Mock(return_value=Mock(returncode=0));monkeypatch.setattr(bootstrap.subprocess,'run',run)
    monkeypatch.setattr('sys.argv',['bootstrap']+(['--migrate-legacy'] if legacy else []))
    bootstrap.main()
    migrations=[call for call in run.call_args_list if 'measurements-migrate' in call.args[0]]
    assert len(migrations)==int(legacy)
