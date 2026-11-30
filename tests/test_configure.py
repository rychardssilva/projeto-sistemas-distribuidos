from scripts import configure


def test_upgrade_adds_collector_without_replacing_existing_credentials(tmp_path, monkeypatch):
    monkeypatch.setattr(configure, 'ROOT', tmp_path)
    (tmp_path/'.env.example').write_text('AUTH_SECRET=generate-locally\nCOLLECTOR_SECRET=generate-locally\nPIPELINE_VERSION=scene-yolov8n-ocr-v3\nINFLUX_TOKEN=\n', encoding='utf-8')
    (tmp_path/'.env').write_text('AUTH_SECRET=preservar\nPIPELINE_VERSION=scene-yolo11n-ocr-v2\nINFLUX_TOKEN=token-externo-privado\n', encoding='utf-8')
    configure.main()
    data = (tmp_path/'.env').read_text(encoding='utf-8')
    assert 'AUTH_SECRET=preservar' in data
    assert 'INFLUX_TOKEN=token-externo-privado' in data
    assert 'PIPELINE_VERSION=scene-yolov8n-enhanced-ocr-v8' in data
    assert len(next(line.split('=', 1)[1] for line in data.splitlines() if line.startswith('COLLECTOR_SECRET='))) == 48
    configure.main()
    assert (tmp_path/'.env').read_text(encoding='utf-8') == data
