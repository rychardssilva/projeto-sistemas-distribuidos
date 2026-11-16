import hashlib
import io
import os
import time
from pathlib import Path
from PIL import Image, ImageOps


class Pipeline:
    def __init__(self):
        import pytesseract
        import ultralytics
        from ultralytics import YOLO
        self.path = Path(os.getenv('YOLO_MODEL', '/models/yolo11n.pt'))
        if not self.path.is_file(): raise RuntimeError('Prepare weights using scripts.prepare_model')
        self.model = YOLO(str(self.path))
        self.versions = {'ultralytics': ultralytics.__version__, 'tesseract': str(pytesseract.get_tesseract_version()), 'weights': self.path.name, 'sha256': hashlib.sha256(self.path.read_bytes()).hexdigest(), 'ocr_languages': 'por+eng'}
        self.conf = float(os.getenv('YOLO_CONFIDENCE', '0.25'))
    def run(self, data, site_id=None):
        import pytesseract
        start = time.monotonic()
        image = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert('RGB')
        prediction = self.model.predict(image, device='cpu', conf=self.conf, verbose=False)[0]
        detections = [{'class': self.model.names[int(box.cls.item())], 'confidence': float(box.conf.item()), 'box': box.xyxy[0].tolist()} for box in prediction.boxes]
        gray = ImageOps.autocontrast(ImageOps.grayscale(image))
        factor = min(2, 2000/max(gray.size)) if max(gray.size) < 2000 else 1
        if factor != 1: gray = gray.resize((int(gray.width*factor), int(gray.height*factor)))
        ocr = pytesseract.image_to_data(gray, lang='por+eng', config='--psm 11', output_type=pytesseract.Output.DICT, timeout=90)
        words = [{'text': word, 'confidence': float(ocr['conf'][i]), 'box': [ocr['left'][i]/factor, ocr['top'][i]/factor, (ocr['left'][i]+ocr['width'][i])/factor, (ocr['top'][i]+ocr['height'][i])/factor]} for i, word in enumerate(ocr['text']) if word.strip()]
        raw = ' '.join(word['text'] for word in words)
        return {'ocr': {'raw': raw, 'normalized': ' '.join(raw.split()), 'state': 'texto reconhecido' if raw.strip() else 'sem texto reconhecido'}, 'ocr_words': words, 'detections': detections, 'image_size': list(image.size), 'duration_seconds': round(time.monotonic()-start, 3), 'versions': self.versions, 'confidence_threshold': self.conf}
