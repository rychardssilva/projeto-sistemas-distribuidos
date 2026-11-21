import math
from datetime import datetime, timezone

def utcnow():
    return datetime.now(timezone.utc)

def timestamp(value):
    if not isinstance(value, str):
        raise ValueError('captured_at deve ser ISO 8601 com fuso')
    dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if dt.tzinfo is None:
        raise ValueError('Timestamp sem fuso não é permitido')
    try:
        return dt.astimezone(timezone.utc)
    except OverflowError:
        raise ValueError('Timestamp fora do intervalo UTC suportado')

def finite(value, minimum=None, maximum=None):
    # Inteiros em Python são finitos; converter um inteiro arbitrariamente grande para
    # float em isfinite() pode causar estouro antes da validação do intervalo.
    if isinstance(value, bool) or not isinstance(value, (int, float)) or (isinstance(value, float) and not math.isfinite(value)):
        raise ValueError('Valor deve ser numérico e finito')
    if minimum is not None and value < minimum or maximum is not None and value > maximum:
        raise ValueError('Valor fora do intervalo permitido')
    return value

def correlate(readings, vase_id, captured_at, capture_id=None, window=600):
    candidates = [r for r in readings if r['meta'].get('site_id', r['meta'].get('vase_id')) == vase_id]
    def delta(r):
        dt = r['captured_at']
        if isinstance(dt, str):
            dt = timestamp(dt)
        return (dt - captured_at).total_seconds()
    eligible = [r for r in candidates if abs(delta(r)) <= window]
    shared = [r for r in eligible if capture_id and r.get('capture_id') == capture_id]
    pool = shared or eligible
    if not pool:
        return {'measurement': None, 'method': 'none', 'window_seconds': window, 'delta_ms': None, 'temporal_warning': False}
    chosen = min(pool, key=lambda r: (abs(delta(r)), delta(r) > 0, r['measurement_id']))
    return {'measurement': chosen, 'method': 'capture_id' if shared else 'nearest', 'delta_ms': round(delta(chosen) * 1000), 'window_seconds': window, 'temporal_warning': abs(delta(chosen)) > window}
