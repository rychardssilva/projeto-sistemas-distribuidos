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


def bright_text_regions(image):
    """Localiza grupos de traços claros, sem pressupor objeto, palavra ou posição."""
    try:
        import cv2
        import numpy as np
    except ImportError:return []
    small=image.copy();small.thumbnail((1600,1600))
    hsv=cv2.cvtColor(np.array(small.convert('RGB')),cv2.COLOR_RGB2HSV)
    mask=cv2.inRange(hsv,np.array([0,0,165]),np.array([180,90,255]))
    mask=cv2.morphologyEx(mask,cv2.MORPH_CLOSE,cv2.getStructuringElement(cv2.MORPH_RECT,(21,5)))
    contours,_=cv2.findContours(mask,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
    sx,sy=image.width/small.width,image.height/small.height
    boxes=[]
    for contour in sorted(contours,key=cv2.contourArea,reverse=True):
        x,y,w,h=cv2.boundingRect(contour)
        if not 40<w<small.width*.9 or not 10<h<small.height*.25 or not 1.3<w/h<20:continue
        box=(max(0,math.floor((x-8)*sx)),max(0,math.floor((y-8)*sy)),min(image.width,math.ceil((x+w+8)*sx)),min(image.height,math.ceil((y+h+8)*sy)))
        if any(overlap(box,old)>.8 for old in boxes):continue
        boxes.append(box)
        if len(boxes)==4:break
    return boxes


def color_variants(region):
    """Separa letras claras de fundos coloridos; não substitui a leitura original."""
    try:
        import cv2
        import numpy as np
    except ImportError:return []
    small=region.convert('RGB');small.thumbnail((2000,2000))
    array=np.array(small)
    hsv=cv2.cvtColor(array,cv2.COLOR_RGB2HSV)
    if float((hsv[:,:,1]>60).mean())<.08:return []
    variants=[]
    minimum=np.array(ImageOps.autocontrast(Image.fromarray(array.min(axis=2))))
    for threshold,opening in ((220,False),(200,True)):
        mask=(minimum>=threshold).astype('uint8')*255
        if not .005<float((mask>0).mean())<.85:continue
        if opening:
            size=max(1,min(7,round(small.width/180)))
            mask=cv2.morphologyEx(mask,cv2.MORPH_OPEN,cv2.getStructuringElement(cv2.MORPH_RECT,(size,size)))
        prepared=ImageOps.expand(Image.fromarray(255-mask),border=12,fill=255)
        variants.append((prepared,small.width/region.width,small.height/region.height,12))
    return variants


def label_variants(region):
    """Compara limiarização local e global em placas já corrigidas de perspectiva."""
    try:
        import cv2
        import numpy as np
    except ImportError:return []
    factor=min(3,2000/max(region.size))
    gray=ImageOps.autocontrast(ImageOps.grayscale(region))
    gray=gray.resize((max(1,round(gray.width*factor)),max(1,round(gray.height*factor))),Image.Resampling.BICUBIC)
    array=np.array(gray)
    adaptive=cv2.adaptiveThreshold(array,255,cv2.ADAPTIVE_THRESH_GAUSSIAN_C,cv2.THRESH_BINARY,31,11)
    _,otsu=cv2.threshold(array,0,255,cv2.THRESH_BINARY+cv2.THRESH_OTSU)
    return [(Image.fromarray(adaptive),factor),(Image.fromarray(otsu),factor)]


def read_object(crop, deadline):
    import pytesseract
    candidates = [(crop, lambda box: box, False)]+[(image,restore,True) for image,restore in label_regions(crop)]
    best, best_score, calls, timeouts = [], -1, 0, 0
    observations=[]
    def attempt(prepared,mode,sx,sy,restore,border=0):
        nonlocal best,best_score,calls,timeouts
        remaining=deadline-time.monotonic()
        if remaining<1:return
        calls+=1
        try:
            data=pytesseract.image_to_data(prepared,lang='por+eng',config=f'--psm {mode}',output_type=pytesseract.Output.DICT,timeout=min(15,remaining))
        except RuntimeError as exc:
            if 'timeout' not in str(exc).lower():raise
            timeouts+=1;return
        words=[]
        for i,text in enumerate(data['text']):
            if not text.strip():continue
            box=[(data['left'][i]-border)/sx,(data['top'][i]-border)/sy,(data['left'][i]+data['width'][i]-border)/sx,(data['top'][i]+data['height'][i]-border)/sy]
            word={'text':text.strip(),'confidence':float(data['conf'][i]),'box':restore(box)}
            if recognized_text([word]):words.append(word)
        words=deduplicate(words)
        observations.extend((word,calls) for word in words)
        if not any(sum(c.isalnum() for c in word['text'])>=3 for word in words):words=[]
        chars=sum(sum(c.isalnum() for c in word['text']) for word in words)
        confidence=sum(word['confidence'] for word in words)/max(1,len(words))
        score=math.log1p(chars)*confidence
        if score>best_score:best,best_score=words,score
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
            attempt(prepared,mode,scale,scale,restore)
        if is_label and deadline-time.monotonic()>=1:
            for prepared,scale in label_variants(region):attempt(prepared,11,scale,scale,restore)
        if not best and deadline-time.monotonic()>=1:
            for prepared,sx,sy,border in color_variants(region):
                for mode in (6,11):attempt(prepared,mode,sx,sy,restore,border)
    if calls and timeouts==calls: raise TimeoutError('OCR excedeu o tempo disponível; tente novamente')
    def supported(word):
        key=''.join(c.casefold() for c in word['text'] if c.isalnum())
        if len(key)>2 or key.isdigit():return True
        # Fragmentos alfabéticos muito curtos precisam reaparecer na mesma posição.
        return len({number for other,number in observations if ''.join(c.casefold() for c in other['text'] if c.isalnum())==key and overlap(word['box'],other['box'])>.55})>=2
    best=[word for word in best if supported(word)]
    return best,calls


def read_scene(image, deadline):
    """Alternativa geral: imagem completa e recortes sobrepostos para textos pequenos."""
    boxes=bright_text_regions(image)+[(0,0,image.width,image.height)]
    if max(image.size)>1600:
        # A sobreposição evita cortar palavras próximas às bordas dos quadrantes.
        for y in (0,.4):
            for x in (0,.4):
                boxes.append((round(image.width*x),round(image.height*y),round(image.width*(x+.6)),round(image.height*(y+.6))))
    words=[];calls=0;regions=0
    for left,top,right,bottom in boxes:
        if deadline-time.monotonic()<1:break
        try:selected,executed=read_object(image.crop((left,top,right,bottom)),deadline)
        except TimeoutError:
            if not words:raise
            break
        calls+=executed;regions+=1
        for word in selected:
            x1,y1,x2,y2=word['box']
            words.append({**word,'box':[max(left,min(right,left+x1)),max(top,min(bottom,top+y1)),max(left,min(right,left+x2)),max(top,min(bottom,top+y2))]})
    return deduplicate(words),calls,regions
