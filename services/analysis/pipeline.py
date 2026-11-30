import hashlib
import io
import os
import time
import math
from pathlib import Path
from PIL import Image, ImageOps
from common.vision import TARGET_CLASSES
from common.ocr import recognized_text
from services.analysis.ocr_engine import read_object, deduplicate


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
        words, regions, calls = [], 0, 0
        for detection in detections:
            x1, y1, x2, y2 = detection['box']
            left, top = max(0, math.floor(x1)), max(0, math.floor(y1))
            right, bottom = min(image.width, math.ceil(x2)), min(image.height, math.ceil(y2))
            if right <= left or bottom <= top: continue
            if time.monotonic()-start >= 90: break
            selected, executed = read_object(image.crop((left, top, right, bottom)), start+90)
            calls += executed
            regions += 1
            for word in selected:
                x1,y1,x2,y2 = word['box']
                words.append({**word,'box':[max(left,min(right,left+x1)),max(top,min(bottom,top+y1)),max(left,min(right,left+x2)),max(top,min(bottom,top+y2))]})
        words = deduplicate(words)
        raw = ' '.join(word['text'] for word in words)
        text = recognized_text(words)
        return {'ocr': {'raw': raw, 'normalized': text, 'state': 'texto reconhecido' if text else 'sem texto reconhecido'}, 'ocr_executed': calls > 0, 'ocr_regions': regions, 'ocr_attempts': calls, 'ocr_words': words, 'detections': detections, 'image_size': list(image.size), 'duration_seconds': round(time.monotonic()-start, 3), 'versions': self.versions, 'confidence_threshold': self.conf}
