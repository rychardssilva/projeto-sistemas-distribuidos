"""Compara OCR anterior e atual em placas sintéticas com texto conhecido."""
import json
import time
import unicodedata
from difflib import SequenceMatcher
from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageFilter, ImageEnhance
import pytesseract
from common.ocr import recognized_text
from services.analysis.ocr_engine import read_object, read_scene, label_regions


def normalize(text):
    return ''.join(c.lower() for c in unicodedata.normalize('NFKD',text) if c.isalnum())


def main():
    # O raio 30 reproduzia uma matriz singular na ordenação antiga dos cantos.
    for radius in range(20,151):
        geometry=Image.new('RGB',(320,320),(50,80,30))
        ImageDraw.Draw(geometry).polygon([(160,160-radius),(160+radius,160),(160,160+radius),(160-radius,160)],fill='white')
        assert label_regions(geometry)
    print('PASS: 131 losangos sem falhas na correção de perspectiva.')
    font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',48)
    results=[]
    for angle,blur in [(0,0),(9,0),(-12,.6)]:
        label=Image.new('RGB',(480,175),'white')
        draw=ImageDraw.Draw(label)
        draw.text((25,15),'Tomilho',font=font,fill='black')
        draw.text((25,80),'Franc\u00eas',font=font,fill='black')
        label=label.rotate(angle,expand=True,fillcolor=(65,95,40)).filter(ImageFilter.GaussianBlur(blur))
        crop=Image.new('RGB',(700,450),(65,95,40));crop.paste(label,(70,80))
        gray=ImageOps.autocontrast(ImageOps.grayscale(crop)).resize((1400,900))
        old=pytesseract.image_to_data(gray,lang='por+eng',config='--psm 6',output_type=pytesseract.Output.DICT,timeout=20)
        before=recognized_text([{'text':text,'confidence':old['conf'][i]} for i,text in enumerate(old['text'])])
        words,calls=read_object(crop,time.monotonic()+90)
        after=recognized_text(words)
        expected=normalize('Tomilho Franc\u00eas')
        a=SequenceMatcher(None,expected,normalize(before)).ratio()
        b=SequenceMatcher(None,expected,normalize(after)).ratio()
        results.append({'angle':angle,'blur':blur,'before':before,'after':after,'before_similarity':a,'after_similarity':b,'attempts':calls})
    print(json.dumps(results,ensure_ascii=False,indent=2))
    assert sum(row['after_similarity'] for row in results)>=sum(row['before_similarity'] for row in results)
    assert all(row['after_similarity']==1 for row in results)
    print('PASS: comparação controlada sem regressão média; três placas lidas integralmente.')
    # Cenas gerais exercitam contraste, cor e baixa iluminação sem palavras predefinidas no leitor.
    scene_font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',64)
    scenes=[]
    for name,background,foreground,brightness in [('papel','white','black',1),('fundo-escuro','#183649','white',1),('fundo-colorido','#512b7a','white',1),('pouca-luz','#183649','white',.45)]:
        scene=Image.new('RGB',(1200,420),background);draw=ImageDraw.Draw(scene)
        if name=='fundo-colorido':
            for x in range(-400,1300,55):draw.line((x,0,x+400,420),fill='#e8a626',width=5)
        draw.text((90,160),'LEITURA AMBIENTAL',font=scene_font,fill=foreground)
        scene=ImageEnhance.Brightness(scene).enhance(brightness)
        words,calls,regions=read_scene(scene,time.monotonic()+35)
        text=recognized_text(words)
        assert normalize(text)==normalize('LEITURA AMBIENTAL'),(name,text)
        scenes.append({'case':name,'text':text,'attempts':calls,'regions':regions})
    for background in ('white','#512b7a','#222222'):
        words,_,_=read_scene(Image.new('RGB',(600,350),background),time.monotonic()+20)
        assert not recognized_text(words)
    print(json.dumps(scenes,ensure_ascii=False,indent=2))
    print('PASS: quatro cenas gerais e três imagens vazias, sem completar palavras.')


if __name__=='__main__':main()
