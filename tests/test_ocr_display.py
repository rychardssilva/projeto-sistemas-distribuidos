from common.ocr import recognized_text
from services.web.app import create_app
from flask import render_template


def test_low_confidence_and_punctuation_are_hidden_but_text_is_retained():
    words = [{'text': 'Squad', 'confidence': 24}, {'text': '—', 'confidence': 81}, {'text': 'A', 'confidence': 99}, {'text': 'errado', 'confidence': float('nan')}]
    assert recognized_text(words) == ''
    words += [{'text': 'ESTUFA', 'confidence': 96}, {'text': '2', 'confidence': 91}, {'text': '25°C', 'confidence': 88}]
    assert recognized_text(words) == 'ESTUFA 2 25°C'


def test_general_text_requires_explicit_fallback_provenance(tmp_path,monkeypatch):
    monkeypatch.setenv('WEB_SECRET','test');monkeypatch.setenv('WEB_DB',str(tmp_path/'web.sqlite'))
    app=create_app();show=app.jinja_env.filters['ocr_text']
    result={'detections':[],'ocr_words':[{'text':'PLACA','confidence':95}]}
    assert show(result)==''
    result.update(ocr_mode='scene_fallback',ocr_executed=True)
    assert show(result)=='PLACA'
    result['ocr_words'][0]['confidence']=20
    assert show(result)==''


def test_existing_results_are_filtered_and_technical_details_are_not_rendered(tmp_path, monkeypatch):
    monkeypatch.setenv('WEB_SECRET', 'test')
    monkeypatch.setenv('WEB_DB', str(tmp_path/'web.sqlite'))
    app = create_app()
    photo = {'site_id': 'estufa-01', 'image_id': 'id', 'captured_at': '2026-11-22T17:39:00-03:00', 'uploaded_at': '2026-11-17T12:00:00-03:00', 'source': 'own_photo'}
    result = {'ocr': {'raw': 'lixo antigo', 'normalized': 'lixo antigo'}, 'ocr_words': [{'text': 'lixo antigo', 'confidence': 25}], 'duration_seconds': 1, 'detections': [], 'versions': {'sha256': 'hash-secreto'}, 'image_size': [100, 100]}
    job = {'status': 'succeeded', 'result': result}
    with app.test_request_context('/'):
        html = render_template('detail.html', photo=photo, jobs=[job], match=None)
        assert 'Texto reconhecido' not in html and 'lixo antigo' not in html
        assert 'hash-secreto' not in html and 'Versões e hash' not in html
        assert 'Nenhum objeto acima' not in html
        result['detections'] = [{'class': 'cup', 'confidence': 0.9, 'box': [0,0,10,10]}]
        result['ocr_words'] = [{'text': 'ESTUFA', 'confidence': 96}, {'text': '02', 'confidence': 92}]
        html = render_template('detail.html', photo=photo, jobs=[job], match=None)
        assert 'Texto reconhecido' in html and 'ESTUFA 02' in html
