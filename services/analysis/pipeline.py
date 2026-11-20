import hashlib
import io
import os
import time
import math
from pathlib import Path
from PIL import Image, ImageOps
from common.vision import TARGET_CLASSES
from common.ocr import recognized_text


class Pipeline:
    def __init__(self):
        import pytesseract
        import ultralytics
        from ultralytics import YOLO
        self.path = Path(os.getenv('YOLO_MODEL', '/models/yolov8n.pt'))
        if not self.path.is_file(): raise RuntimeError('Prepare weights using scripts.prepare_model')
        self.model = YOLO(str(self.path))
        self.versions = {'ultralytics': ultralytics.__version__, 'tesseract': str(pytesseract.get_tesseract_version()), 'weights': self.path.name, 'sha256': hashlib.sha256(self.path.read_bytes()).hexdigest(), 'ocr_languages': 'por+eng'}
        self.conf = float(os.getenv('YOLO_CONFIDENCE', '0.25'))
    def run(self, data, site_id=None):
        start = time.monotonic()
        image = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert('RGB')
        prediction = self.model.predict(image, device='cpu', conf=self.conf, verbose=False)[0]
        detections = [{'class': self.model.names[int(box.cls.item())], 'confidence': float(box.conf.item()), 'box': box.xyxy[0].tolist()} for box in prediction.boxes if self.model.names[int(box.cls.item())] in TARGET_CLASSES]
        words, seen, regions = [], set(), 0
        for detection in detections:
            import pytesseract
            x1, y1, x2, y2 = detection['box']
            left, top = max(0, math.floor(x1)), max(0, math.floor(y1))
            right, bottom = min(image.width, math.ceil(x2)), min(image.height, math.ceil(y2))
            if right <= left or bottom <= top: continue
            gray = ImageOps.autocontrast(ImageOps.grayscale(image.crop((left, top, right, bottom))))
            factor = min(2, 2000/max(gray.size)) if max(gray.size) < 2000 else 1
            if factor != 1: gray = gray.resize((max(1, int(gray.width*factor)), max(1, int(gray.height*factor))))
            remaining = 90-(time.monotonic()-start)
            if remaining <= 0: raise TimeoutError('Limite de tempo do OCR por fotografia')
            ocr = pytesseract.image_to_data(gray, lang='por+eng', config='--psm 6', output_type=pytesseract.Output.DICT, timeout=remaining)
            regions += 1
            for i, word in enumerate(ocr['text']):
                if not word.strip(): continue
                box = [left+ocr['left'][i]/factor, top+ocr['top'][i]/factor, left+(ocr['left'][i]+ocr['width'][i])/factor, top+(ocr['top'][i]+ocr['height'][i])/factor]
                key = (word.casefold(), tuple(round(value/4) for value in box))
                if key in seen: continue
                seen.add(key)
                words.append({'text': word, 'confidence': float(ocr['conf'][i]), 'box': box})
        raw = ' '.join(word['text'] for word in words)
        text = recognized_text(words)
        return {'ocr': {'raw': raw, 'normalized': text, 'state': 'texto reconhecido' if text else 'sem texto reconhecido'}, 'ocr_executed': regions > 0, 'ocr_regions': regions, 'ocr_words': words, 'detections': detections, 'image_size': list(image.size), 'duration_seconds': round(time.monotonic()-start, 3), 'versions': self.versions, 'confidence_threshold': self.conf}
