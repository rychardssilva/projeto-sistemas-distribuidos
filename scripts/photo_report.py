"""Gera relatório a partir das saídas persistidas, sem conclusões fixas."""
import json
from pathlib import Path

def main():
    report=json.loads(Path('docs/evidencias/photo-evaluation.json').read_text(encoding='utf-8'))
    lines=['# Avaliação fotográfica', '', 'Fonte: docs/evidencias/photo-evaluation.json. Origens e licenças em datasets/photos/manifest.json.', '', 'Resultados antigos são históricos. Sucesso técnico não garante reconhecimento correto; texto sem anotação prévia não tem precisão aferida.', '', '| Arquivo | Origem | Versão | Estado | OCR |', '|---|---|---|---|---|']
    for row in report['records']:
        job=row['job']
        text=job.get('result',{}).get('ocr',{}).get('raw','').replace('|',' / ').replace(chr(10),' ')
        lines.append(f"| {row['file']} | {row['kind']} | {job.get('pipeline_version','não registrada')} | {job['status']} | {text or '(sem texto)'} |")
    lines += ['', 'Coleta e ensaio: [guia](COLETA_E_ENSAIO_DO_GRUPO.md). Para nova avaliação: python -m scripts.evaluate_photos.']
    Path('docs/AVALIACAO_FOTOGRAFICA.md').write_text(chr(10).join(lines)+chr(10),encoding='utf-8')

if __name__=='__main__':main()
