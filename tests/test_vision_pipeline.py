import io
import sys
from types import SimpleNamespace
from unittest.mock import Mock
from PIL import Image
from services.analysis.pipeline import Pipeline


def pipeline(classes):
    model = Mock()
    model.names = {0: 'person', 1: 'cup', 2: 'vase', 3: 'potted plant'}
    boxes = [SimpleNamespace(cls=SimpleNamespace(item=lambda n=n: n), conf=SimpleNamespace(item=lambda: 0.95), xyxy=[SimpleNamespace(tolist=lambda: [20, 10, 80, 60])]) for n in classes]
    model.predict.return_value = [SimpleNamespace(boxes=boxes)]
    value = Pipeline.__new__(Pipeline)
    value.model, value.conf, value.versions = model, 0.25, {'tesseract': 'test'}
    return value


def image():
    data = io.BytesIO()
    Image.new('RGB', (100, 80), 'white').save(data, format='PNG')
    return data.getvalue()


def test_no_target_does_not_execute_ocr(monkeypatch):
    ocr = Mock(side_effect=AssertionError('Não deve executar OCR'))
    monkeypatch.setitem(sys.modules, 'pytesseract', SimpleNamespace(image_to_data=ocr, Output=SimpleNamespace(DICT='dict')))
    result = pipeline([0]).run(image())
    assert result['detections'] == [] and not result['ocr_executed']
    assert result['ocr_words'] == [] and result['ocr']['normalized'] == ''
    ocr.assert_not_called()


def test_targets_use_cropped_regions_and_restore_word_coordinates(monkeypatch):
    def ocr(region, **kwargs):
        assert region.size == (120, 100)
        return {'text': ['ESTUFA', '02'], 'conf': [95, 94], 'left': [0, 40], 'top': [0, 0], 'width': [40, 20], 'height': [20, 20]}
    mock = Mock(side_effect=ocr)
    monkeypatch.setitem(sys.modules, 'pytesseract', SimpleNamespace(image_to_data=mock, Output=SimpleNamespace(DICT='dict')))
    for target in (1, 2, 3):
        result = pipeline([0, target]).run(image())
        assert len(result['detections']) == 1 and result['ocr_executed']
        assert result['ocr']['normalized'] == 'ESTUFA 02'
        assert result['ocr_words'][0]['box'] == [20, 10, 40, 20]
