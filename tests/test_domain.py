import io
import pytest
from PIL import Image
from common.domain import correlate, finite, label_check, timestamp
from services.media.app import validate_image

def reading(seconds, vase='01', mid='a', capture=None):
    return {'measurement_id': mid, 'captured_at': timestamp(f'2026-11-14T14:30:{seconds:02d}+00:00'), 'meta': {'vase_id': vase}, 'capture_id': capture}

@pytest.mark.parametrize('seconds,expected', [(0, 'a'), (3, 'a'), (5, 'a'), (6, 'b')])
def test_nearest(seconds, expected):
    result = correlate([reading(0), reading(10, mid='b')], '01', reading(seconds)['captured_at'])
    assert result['measurement']['measurement_id'] == expected

def test_outside_window_other_vase_and_capture_alert():
    assert correlate([reading(0)], '01', reading(6)['captured_at'])['measurement'] is None
    assert correlate([reading(0, '02')], '01', reading(0)['captured_at'])['measurement'] is None
    result = correlate([reading(0, capture='shared')], '01', reading(20)['captured_at'], 'shared')
    assert result['temporal_warning'] and result['delta_ms'] == -20000

def test_timestamp_and_numbers():
    assert timestamp('2026-11-14T12:00:00-03:00').hour == 15
    for value in ['2026-11-14T12:00:00', 'broken', None, '0001-01-01T00:00:00+03:00', '9999-12-31T23:59:59-03:00']:
        with pytest.raises((ValueError, TypeError)): timestamp(value)
    for value in [float('nan'), float('inf'), True, '20']:
        with pytest.raises(ValueError): finite(value)

@pytest.mark.parametrize('text,expected', [('VASO 01', 'corresponde'), ('vaso 02', 'diverge'), ('', 'ilegível'), ('VASO 01 VASO 02', 'ambíguo')])
def test_labels(text, expected): assert label_check(text, '01')['state'] == expected

def test_image_validation():
    data = io.BytesIO()
    Image.new('RGB', (100, 100)).save(data, format='PNG')
    assert validate_image(data.getvalue()) == 'image/png'
    with pytest.raises(ValueError): validate_image(b'not a picture')

def test_truncated_jpeg_rejected():
    data = io.BytesIO()
    Image.new('RGB', (100, 100)).save(data, format='JPEG')
    assert validate_image(data.getvalue()) == 'image/jpeg'
    with pytest.raises(ValueError): validate_image(data.getvalue()[:-10])

@pytest.mark.parametrize('value', [10**400, -(10**400)])
def test_large_integer_out_of_sensor_range(value):
    with pytest.raises(ValueError):
        finite(value, -50, 100)
