import json
from scripts import configure


def test_s3_config_separates_read_write_and_preserves_secrets(tmp_path,monkeypatch):
    monkeypatch.setattr(configure,'ROOT',tmp_path)
    values={prefix+suffix:prefix+suffix for prefix in ('S3','S3_READ','S3_WRITE') for suffix in ('_ACCESS_KEY','_SECRET_KEY')}
    configure.storage_config(values)
    identities=json.loads((tmp_path/'.local/s3.json').read_text())['identities']
    assert identities[1]['actions']==['Read:photos','List:photos']
    assert identities[2]['actions']==['Write:photos']
    assert len({entry['credentials'][0]['accessKey'] for entry in identities})==3
