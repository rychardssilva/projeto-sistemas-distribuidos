"""Extrai a data original da câmera; nunca usa a data de envio como captura."""
import io
import re
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from PIL import Image


def camera_capture(data):
    try:
        with Image.open(io.BytesIO(data)) as image:
            exif = image.getexif()
            details = exif.get_ifd(34665) if 34665 in exif else {}
            original = details.get(36867) or exif.get(36867)
            if not original:
                return None
            def clean(value):
                if isinstance(value, bytes): value = value.decode('ascii')
                return str(value).strip('\x00 ')
            at = datetime.strptime(clean(original), '%Y:%m:%d %H:%M:%S')
            subseconds = details.get(37521) or exif.get(37521)
            if subseconds:
                fraction = clean(subseconds)
                if not fraction.isdigit(): raise ValueError('Subsegundos EXIF inválidos')
                at = at.replace(microsecond=int((fraction+'000000')[:6]))
            offset = details.get(36881) or exif.get(36881)
            if offset:
                offset = clean(offset)
                if not re.fullmatch(r'[+-]\d{2}:\d{2}', offset): raise ValueError('Offset EXIF inválido')
                at = datetime.fromisoformat(at.isoformat()+offset)
            else:
                at = at.replace(tzinfo=ZoneInfo('America/Sao_Paulo'))
            return {'captured_at': at.astimezone(timezone.utc), 'captured_at_source': 'exif', 'camera_offset_present': bool(offset)}
    except (ValueError, TypeError, OSError, KeyError, OverflowError, UnicodeError) as exc:
        raise ValueError('Metadados de captura inválidos; use o arquivo original da câmera') from exc
