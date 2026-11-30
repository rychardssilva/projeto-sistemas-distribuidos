import sys
import time
from types import SimpleNamespace
from unittest.mock import Mock
import pytest
from PIL import Image
from services.analysis.ocr_engine import deduplicate, read_object, read_scene, order_quad
from itertools import permutations


def test_overlapping_fragments_are_not_repeated_but_distinct_labels_remain():
    words=[{'text':'Tomilh','confidence':85,'box':[0,0,60,20]}, {'text':'Tomilho','confidence':97,'box':[0,0,65,20]}, {'text':'Francês','confidence':95,'box':[70,0,130,20]}, {'text':'Tomilho','confidence':96,'box':[0,50,65,70]}]
    assert [w['text'] for w in deduplicate(words)]==['Tomilho','Francês','Tomilho']


def test_reading_selects_one_variant_and_rejects_isolated_noise(monkeypatch):
    def data(text,conf): return {'text':text,'conf':conf,'left':[0]*len(text),'top':[0,30][:len(text)],'width':[70]*len(text),'height':[20]*len(text)}
    mock=Mock(side_effect=[data(['Tomilh'],[82]),data(['Tomilho','Francês'],[97,96])])
    monkeypatch.setitem(sys.modules,'pytesseract',SimpleNamespace(image_to_data=mock,Output=SimpleNamespace(DICT='dict')))
    monkeypatch.setattr('services.analysis.ocr_engine.label_regions',lambda image:[])
    words,calls=read_object(Image.new('RGB',(100,80),'white'),time.monotonic()+20)
    assert [word['text'] for word in words]==['Tomilho','Francês'] and calls==2
    mock.side_effect=[data(['ec'],[95]),data(['4'],[99])]
    assert read_object(Image.new('RGB',(100,80),'white'),time.monotonic()+20)[0]==[]


def test_total_timeout_is_not_reported_as_successful_empty_text(monkeypatch):
    monkeypatch.setitem(sys.modules,'pytesseract',SimpleNamespace(image_to_data=Mock(side_effect=RuntimeError('Tesseract process timeout')),Output=SimpleNamespace(DICT='dict')))
    monkeypatch.setattr('services.analysis.ocr_engine.label_regions',lambda image:[])
    with pytest.raises(TimeoutError): read_object(Image.new('RGB',(100,80),'white'),time.monotonic()+20)


def test_larger_crop_compares_extra_scale_and_restores_coordinates(monkeypatch):
    def result(words):return {'text':words,'conf':[95]*len(words),'left':[30]*len(words),'top':[0,30][:len(words)],'width':[90]*len(words),'height':[30]*len(words)}
    ocr=Mock(side_effect=[result(['Alecrim']),result(['Alecrim']),result(['Alecrim','Prostrado']),result(['Alecrim'])])
    monkeypatch.setitem(sys.modules,'pytesseract',SimpleNamespace(image_to_data=ocr,Output=SimpleNamespace(DICT='dict')))
    monkeypatch.setattr('services.analysis.ocr_engine.label_regions',lambda image:[])
    words,calls=read_object(Image.new('RGB',(300,300),'white'),time.monotonic()+20)
    assert calls==4 and [word['text'] for word in words]==['Alecrim','Prostrado']
    assert words[1]['box']==[10,10,40,20]


def test_symmetric_diamond_always_keeps_four_distinct_corners():
    corners=[(160,130),(190,160),(160,190),(130,160)]
    for permutation in permutations(corners):
        ordered=order_quad(permutation)
        assert len(set(ordered))==4
        assert ordered==corners


def test_scene_tiles_preserve_positions_and_remove_overlap(monkeypatch):
    word={'text':'PLACA','confidence':95,'box':[100,100,200,150]}
    global_word={**word,'box':[900,900,1000,950]}
    calls=Mock(side_effect=[([global_word],2),([],2),([],2),([],2),([word],2)])
    monkeypatch.setattr('services.analysis.ocr_engine.read_object',calls)
    words,attempts,regions=read_scene(Image.new('RGB',(2000,2000)),time.monotonic()+10)
    assert calls.call_count==5 and attempts==10 and regions==5
    assert words==[global_word]


def test_small_scene_does_not_create_unnecessary_tiles(monkeypatch):
    calls=Mock(return_value=([],2))
    monkeypatch.setattr('services.analysis.ocr_engine.read_object',calls)
    assert read_scene(Image.new('RGB',(300,200)),time.monotonic()+10)==([],2,1)
    calls.assert_called_once()


@pytest.mark.parametrize('repeat,expected',[(False,['ABC']),(True,['ABC','HE'])])
def test_short_alphabetic_fragments_require_corroboration(monkeypatch,repeat,expected):
    def result(words):return {'text':words,'conf':[95]*len(words),'left':[0,80][:len(words)],'top':[0]*len(words),'width':[60]*len(words),'height':[20]*len(words)}
    ocr=Mock(side_effect=[result(['ABC','HE']),result(['ABC','HE'] if repeat else ['ABC'])])
    monkeypatch.setitem(sys.modules,'pytesseract',SimpleNamespace(image_to_data=ocr,Output=SimpleNamespace(DICT='dict')))
    monkeypatch.setattr('services.analysis.ocr_engine.label_regions',lambda image:[])
    words,_=read_object(Image.new('RGB',(100,80),'white'),time.monotonic()+10)
    assert [word['text'] for word in words]==expected
