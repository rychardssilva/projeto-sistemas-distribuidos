"""Compara leituras reais de recortes, sem completar ou inventar palavras."""
import math
import time
from PIL import Image, ImageOps, ImageFilter
from common.ocr import recognized_text


def overlap(a, b):
    area = max(0, min(a[2],b[2])-max(a[0],b[0]))*max(0, min(a[3],b[3])-max(a[1],b[1]))
    return area/max(1, min((a[2]-a[0])*(a[3]-a[1]), (b[2]-b[0])*(b[3]-b[1])))


def deduplicate(words):
    selected = []
    for word in sorted(words, key=lambda word: word['confidence'], reverse=True):
        if any(overlap(word['box'], old['box']) > .55 for old in selected): continue
        selected.append(word)
    # Ordena linhas com tolerância proporcional à altura das letras.
    lines = []
    for word in sorted(selected, key=lambda word: (word['box'][1], word['box'][0])):
        center = (word['box'][1]+word['box'][3])/2
        line = next((line for line in lines if abs(line[0]-center) <= max(4,(word['box'][3]-word['box'][1])*.6)), None)
        if line is None: lines.append([center,[word]])
        else: line[1].append(word)
    return [word for _,line in sorted(lines) for word in sorted(line,key=lambda word: word['box'][0])]


def order_quad(points):
    # Ordenar por ângulo evita escolher o mesmo canto duas vezes em losangos simétricos.
    x=sum(point[0] for point in points)/4
    y=sum(point[1] for point in points)/4
    ordered=sorted(points,key=lambda point:math.atan2(point[1]-y,point[0]-x))
    first=min(range(4),key=lambda i:(sum(ordered[i]),ordered[i][1],ordered[i][0]))
    return ordered[first:]+ordered[:first]


def label_regions(crop):
    """Procura placas claras, inclusive inclinadas; coordenadas voltam ao recorte original."""
    try:
        import cv2
        import numpy as np
    except ImportError: return []
    array = np.array(crop)
    gray = cv2.cvtColor(array, cv2.COLOR_RGB2GRAY)
    _, mask = cv2.threshold(gray, 180, 255, cv2.THRESH_BINARY)
    contours,_ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    regions = []
    for contour in sorted(contours, key=cv2.contourArea, reverse=True):
        area = cv2.contourArea(contour)
        if not 200 <= area <= crop.width*crop.height*.85: continue
        perimeter = cv2.arcLength(contour, True)
        polygon = cv2.approxPolyDP(contour, .025*perimeter, True)
        if len(polygon)!=4 or not cv2.isContourConvex(polygon): continue
        points = polygon.reshape(4,2).astype('float32')
        ordered = np.array(order_quad(points.tolist()),dtype='float32')
        width = int(max(np.linalg.norm(ordered[1]-ordered[0]),np.linalg.norm(ordered[2]-ordered[3])))
        height = int(max(np.linalg.norm(ordered[3]-ordered[0]),np.linalg.norm(ordered[2]-ordered[1])))
        if min(width,height)<15 or max(width/height,height/width)>10: continue
        target = np.array([[0,0],[width-1,0],[width-1,height-1],[0,height-1]],dtype='float32')
        matrix = cv2.getPerspectiveTransform(ordered,target)
        try: inverse = np.linalg.inv(matrix)
        except np.linalg.LinAlgError: continue
        warped = Image.fromarray(cv2.warpPerspective(array,matrix,(width,height),borderValue=(255,255,255)))
        def restore(box, inverse=inverse):
            points = np.array([[[box[0],box[1]],[box[2],box[1]],[box[2],box[3]],[box[0],box[3]]]],dtype='float32')
            original = cv2.perspectiveTransform(points,inverse)[0]
            return [float(original[:,0].min()),float(original[:,1].min()),float(original[:,0].max()),float(original[:,1].max())]
        regions.append((warped,restore))
        if len(regions)==2: break
    return regions


def read_object(crop, deadline):
    import pytesseract
    candidates = [(crop, lambda box: box, False)]+[(image,restore,True) for image,restore in label_regions(crop)]
    best, best_score, calls, timeouts = [], -1, 0, 0
    for region,restore,is_label in candidates:
        gray = ImageOps.autocontrast(ImageOps.grayscale(region))
        factor = min(3 if is_label else 2, 2000/max(gray.size))
        if factor != 1: gray = gray.resize((max(1,round(gray.width*factor)),max(1,round(gray.height*factor))), Image.Resampling.LANCZOS)
        variants = [(gray, 11, factor), (gray, 6, factor)]
        larger_factor=min(3,2000/max(region.size))
        if not is_label and max(region.size)>=240 and larger_factor>factor*1.2:
            # Uma segunda reamostragem pode preservar traços finos que somem no primeiro recorte.
            enlarged=ImageOps.autocontrast(ImageOps.grayscale(region)).resize((max(1,round(region.width*larger_factor)),max(1,round(region.height*larger_factor))),Image.Resampling.BICUBIC)
            variants += [(enlarged,11,larger_factor),(enlarged,6,larger_factor)]
        if is_label:
            # Usa limiarização apenas como alternativa; o original continua concorrendo.
            binary = gray.filter(ImageFilter.MedianFilter(3)).point(lambda value: 255 if value>150 else 0)
            variants += [(binary, 6, factor), (gray, 7, factor)]
        for prepared, mode, scale in variants:
            remaining = deadline-time.monotonic()
            if remaining<1: break
            calls += 1
            try:
                data = pytesseract.image_to_data(prepared, lang='por+eng', config=f'--psm {mode}', output_type=pytesseract.Output.DICT, timeout=min(15,remaining))
            except RuntimeError as exc:
                if 'timeout' not in str(exc).lower(): raise
                timeouts += 1
                continue
            words = []
            for i,text in enumerate(data['text']):
                if not text.strip(): continue
                box = [data['left'][i]/scale,data['top'][i]/scale,(data['left'][i]+data['width'][i])/scale,(data['top'][i]+data['height'][i])/scale]
                word = {'text': text.strip(),'confidence':float(data['conf'][i]),'box':restore(box)}
                if recognized_text([word]): words.append(word)
            words = deduplicate(words)
            # Letras ou dígitos curtos isolados em texturas não bastam para afirmar que há texto.
            if not any(sum(c.isalnum() for c in word['text'])>=3 for word in words): words=[]
            chars = sum(sum(c.isalnum() for c in word['text']) for word in words)
            confidence = sum(word['confidence'] for word in words)/max(1,len(words))
            # Seleciona uma tentativa inteira; não concatena variantes incompatíveis.
            score = math.log1p(chars)*confidence
            if score>best_score: best,best_score = words,score
    if calls and timeouts==calls: raise TimeoutError('OCR excedeu o tempo disponível; tente novamente')
    return best,calls
