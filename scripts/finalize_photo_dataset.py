"""Persiste as anotações da inspeção visual realizada antes de executar os modelos."""
import hashlib
import json
from pathlib import Path

PROMPTS = [
    "Edit this licensed CC0 photo for an explicitly AI-edited computer-vision test fixture. Preserve the photograph composition, plants, pot and background as closely as possible. Add one white rectangular paper label to the visible front wall of the foreground pot at bottom center, with large clearly legible black sans-serif text exactly 'VASO 01'. Fit the label within the visible pot surface, natural slight perspective and light, no other changes, no additional text, no watermark. Output a single portrait image, maximum 1536 pixels tall. This is a digital compositing test, not documentary evidence.",
    "Edit target: licensed CC0 photograph. Create explicitly AI-edited computer vision fixture. Preserve plant, terracotta pot, wall, framing, lighting and the original timestamp watermark. Add one white paper tag on a short stick planted in the soil, centered and facing the camera, with clear large bold black text exactly 'VASO 02'. Natural perspective, no other labels or added text. Output portrait maximum 1536 pixels tall. This is an artificial label insertion, not an authentic photographed label.",
    "Edit target: licensed CC0 photograph of glass vase. Make an explicitly AI-edited OCR ambiguity test image. Preserve vase, white wall, table, portrait framing and light. Add two separate white paper cards standing on the table beside the vase, one on its left and one on its right. Left card text exactly 'VASO 01', right card text exactly 'VASO 02', each large black bold sans-serif and clearly readable. Both cards should be fully visible without blocking the vase. No other text. Output portrait maximum 1536 pixels tall. Digital test composition, not a real captured labeled scene.",
    "Edit target: CC0 photograph of a decorated ceramic vase. Create an explicitly AI-edited difficult OCR test. Preserve vase and all decoration, reflections, background, camera angle and framing. Add a small white paper label on the front upper third of the vase with gray faded text 'VASO 01', tilted about 25 degrees, partly obscured by a strip of opaque tape that covers the two digits completely. The visible label should read only 'VASO' with the number completely unreadable; this intentionally tests missing identification. Do not reveal the number elsewhere. No other added text. Portrait maximum 1536 pixels tall. Artificial label test, not documentary evidence.",
]

def main():
    folder = Path('datasets/photos')
    rows = json.loads((folder/'manifest.json').read_text(encoding='utf-8'))
    rows = [r for r in rows if r['kind'] == 'authorized_photo']
    assert len(rows) == 12
    for row in rows:
        row['annotation_status'] = 'visually_reviewed_by_assistant_before_inference'
        row['annotation_note'] = 'No visible VASO number label. Target is vase OR potted plant; presence only, not bounding-box ground truth.'
    rows[5]['expected_target_present'] = None
    rows[5]['annotation_note'] += ' Container obscured/uncertain; excluded from target presence scoring, retained in technical and OCR evaluation.'
    rows[10]['annotation_note'] += ' Original source already contains borders and the word NATURE; preserved.'
    for index, (parent, state, labels) in enumerate([
        (0, 'corresponde', ['VASO 01']), (1, 'diverge', ['VASO 02']),
        (3, 'ambíguo', ['VASO 01', 'VASO 02']), (2, 'ilegível', [])], 1):
        base = rows[parent]
        name = f'edited-{index:02d}.png'
        rows.append({**base, 'file': name, 'title': 'AI-edited test '+str(index),
                     'kind': 'digitally_edited', 'source': 'digitally_edited', 'parent_file': base['file'],
                     'author': base['author']+'; digital adaptation with OpenAI image_gen',
                     'modifications': 'Generative AI edit: digital labels; other pixels may also differ. Not a physical capture.',
                     'download_url': None, 'sha256': hashlib.sha256((folder/name).read_bytes()).hexdigest(),
                     'expected_target_present': True, 'expected_state': state, 'expected_labels': labels,
                     'annotation_note': 'Generated output visually checked before inference. '+('Number completely covered by tape.' if index == 4 else 'Label text visible.'),
                     'generation_prompt': PROMPTS[index-1], 'generation_tool': 'built-in image_gen',
                     'license_note': 'Underlying photo CC0; AI adaptation disclosed; original author did not create the added label.'})
    (folder/'manifest.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding='utf-8')
    lines = ['# Fotografias e atribuições', '', '12 fotografias autorizadas + 4 adaptações por IA. Horários são do cenário simulado. Imagens editadas não são capturas físicas com etiquetas.', '', '| Arquivo | Autor | Licença | Fonte | Alteração |', '|---|---|---|---|---|']
    for row in rows:
        lines.append(f"| {row['file']} | {row['author']} | [{row['license']}]({row['license_url']}) | [fonte]({row['source_url']}) | {row['modifications']} |")
    lines += ['', 'Os quatro prompts completos e hashes estão em manifest.json. Imagens 05, 06 e 07 são CC BY-SA 4.0; as demais fontes são CC0. Licenças das imagens são separadas da licença do código.', '', 'A anotação de presença é binária (vase/potted plant), não mAP nem qualidade de caixas. photo-06 é incerta e excluída apenas dessa métrica. Nenhuma expectativa foi escolhida a partir da saída do modelo.']
    (folder/'README.md').write_text('\n'.join(lines)+'\n', encoding='utf-8')

if __name__ == '__main__': main()
