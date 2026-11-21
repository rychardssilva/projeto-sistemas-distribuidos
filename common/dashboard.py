"""Resumo ambiental e séries independentes por local e sensor."""
from collections import defaultdict
from datetime import timedelta
from common.domain import timestamp

METRICS = {'temperature_c': ('Temperatura', '°C'), 'humidity_pct': ('Umidade relativa', '%'), 'pressure_hpa': ('Pressão atmosférica', 'hPa')}


def overview(rows, maximum=400):
    ordered = sorted(rows, key=lambda r: (timestamp(r['captured_at']) if isinstance(r['captured_at'], str) else r['captured_at'], r['measurement_id']))
    result = {'total': len(ordered), 'latest': ordered[-1] if ordered else None, 'metrics': {}, 'series': []}
    for field in METRICS:
        values = [row[field] for row in ordered if isinstance(row.get(field), (int, float))]
        result['metrics'][field] = {'min': min(values) if values else None, 'max': max(values) if values else None, 'mean': round(sum(values)/len(values), 2) if values else None}
    groups = defaultdict(list)
    for row in ordered:
        groups[(row['meta'].get('site_id', row['meta'].get('vase_id')), row['meta'].get('sensor_id', 'sensor'))].append(row)
    for (site, sensor), group in groups.items():
        for field, (label, unit) in METRICS.items():
            points = []
            segment = 0
            previous = None
            for row in group:
                if field not in row: continue
                at = timestamp(row['captured_at']) if isinstance(row['captured_at'], str) else row['captured_at']
                # Lacunas superiores a duas cadências não são desenhadas como uma linha contínua.
                if previous and at-previous > timedelta(minutes=20): segment += 1
                previous = at
                points.append({'t': at.isoformat(), 'v': row[field], 'segment': segment})
            if len(points) > maximum:
                # Mantém extremos de cada faixa para não esconder picos ao reduzir o gráfico.
                sampled = [points[0]]
                width = max(1, (len(points)+maximum//2-1)//(maximum//2))
                for index in range(0, len(points), width):
                    part = points[index:index+width]
                    sampled.extend(sorted({id(p): p for p in (min(part, key=lambda p: p['v']), max(part, key=lambda p: p['v']))}.values(), key=lambda p: p['t']))
                points = sorted({p['t']: p for p in [*sampled, points[-1]]}.values(), key=lambda p: p['t'])
            if points:
                result['series'].append({'site_id': site, 'sensor_id': sensor, 'field': field, 'label': label, 'unit': unit, 'points': points})
    return result
