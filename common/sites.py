"""Locais disponíveis no cenário ambiental de demonstração."""
import re
import unicodedata

SITES = {f'estufa-{number:02d}': f'Estufa {number:02d}' for number in range(1, 6)}


def normalize_site_id(value):
    if not isinstance(value, str): raise ValueError('Informe o identificador do local.')
    value = ''.join(c for c in unicodedata.normalize('NFKD', value.strip()) if not unicodedata.combining(c)).lower()
    value = re.sub(r'\s+', '-', value)
    if not re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,63}', value):
        raise ValueError('Use até 64 letras, números, hífens ou sublinhados no identificador. Espaços viram hífens; acentos e maiúsculas são ajustados automaticamente.')
    return value
