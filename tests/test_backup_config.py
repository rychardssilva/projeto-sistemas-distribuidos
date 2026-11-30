import pytest
from scripts import backup


@pytest.mark.parametrize('changed',['.env','s3.json','influx.json','influx-token','sensor.json','sensor-token','mqtt-password','sensor-influx-access.json'])
def test_restore_rejects_configuration_from_another_installation(tmp_path,monkeypatch,changed):
    root=tmp_path/'project';saved=tmp_path/'backup'
    (root/'.local').mkdir(parents=True);(saved/'private').mkdir(parents=True)
    for name in ('.env','s3.json','influx.json','influx-token','sensor.json','sensor-token','mqtt-password','sensor-influx-access.json'):
        target=root/name if name=='.env' else root/'.local'/name
        target.write_text('original')
        (saved/'private'/name).write_text('original')
    monkeypatch.setattr(backup,'ROOT',root)
    backup.validate_restore_config(saved)
    path=root/changed if changed=='.env' else root/'.local'/changed
    path.write_text('outra configuracao')
    with pytest.raises(RuntimeError): backup.validate_restore_config(saved)


@pytest.mark.parametrize('added',[True,False])
def test_restore_rejects_added_or_missing_token_file(tmp_path,monkeypatch,added):
    root=tmp_path/'project';saved=tmp_path/'backup'
    (root/'.local').mkdir(parents=True);(saved/'private').mkdir(parents=True)
    (root/'.env').write_text('original');(saved/'private/.env').write_text('original')
    target=root/'.local/influx-token' if added else saved/'private/influx-token'
    target.write_text('private-test-token')
    monkeypatch.setattr(backup,'ROOT',root)
    with pytest.raises(RuntimeError): backup.validate_restore_config(saved)
