"""Gera um relatório fotográfico para revisão a partir dos resultados reais persistidos."""
import json
from pathlib import Path

def main():
    report = json.loads(Path('docs/evidencias/photo-evaluation.json').read_text(encoding='utf-8'))
    thresholds = json.loads(Path('docs/evidencias/photo-thresholds.json').read_text())
    lines = ['# Avaliação fotográfica e material de demonstração', '',
             '15/11/2026. Conjunto: **12 fotografias autorizadas + 4 adaptações por IA**, além das 12 fixtures sintéticas anteriores. As 16 imagens foram processadas por OAuth/APIs, S3 privado, MongoDB, YOLO11n e Tesseract reais em tarefas novas.', '',
             'Fontes, autores, licenças, hashes, expectativas e prompts: [manifesto](../datasets/photos/manifest.json) e [atribuições](../datasets/photos/README.md). Originais 05/06/07: CC BY-SA 4.0; demais fontes: CC0. As adaptações usam apenas fontes CC0. O cenário tem horário simulado, não captura contemporânea.', '',
             '## Resultados separados', '', '| Grupo | Execuções técnicas | Estados de etiqueta corretos | TP / FN / FP / TN | Excluídos por incerteza |', '|---|---|---|---|---|']
    for kind, group in report['groups'].items():
        c = group['target_presence_confusion']
        lines.append(f"| {kind} | {group['technical_success']}/{group['total']} | {group['label_state_correct']}/{group['total']} | {c['TP']} / {c['FN']} / {c['FP']} / {c['TN']} | {group['uncertain_target_excluded']} |")
    lines += ['', '**Interpretação:** nas 12 fotos originais não existe etiqueta VASO física. Acertar 12/12 estados ilegível significa não inventar esse padrão, não ler corretamente 12 etiquetas. Nas quatro montagens, 3/4 estados coincidiram; edited-02 possui VASO 02 visível, mas o OCR não o leu. Esse erro continua salvo e visível.', '',
              'A presença do objeto é a detecção de pelo menos uma classe vase ou potted plant. Nas fotos originais, 5/7 positivos claros foram detectados e 4/4 negativos não tiveram alvo detectado. photo-06 tem recipiente encoberto/incerto e não entra nessa métrica. Não há anotações de caixas, portanto não se calcula mAP. Trata-se de amostra pequena por conveniência, sem estimativa de generalização.', '',
              '## Comparação exploratória de limiares', '', '| Limiar | Fotos: TP/FN/FP/TN | Editadas: TP/FN/FP/TN |', '|---|---|---|']
    for threshold, value in thresholds['thresholds'].items():
        groups = value['groups']
        cells = ['/'.join(str(groups[kind][key]) for key in ('TP', 'FN', 'FP', 'TN')) for kind in ('authorized_photo', 'digitally_edited')]
        lines.append('| '+threshold+' | '+' | '.join(cells)+' |')
    lines += ['', 'Mantido limiar **0,25**: os quatro valores ensaiados tiveram a mesma classificação de presença nesta amostra. Não houve treinamento nem alteração dos pesos/pipeline. A comparação usa a mesma amostra e não é calibração independente de campo. Detecções e confianças de todos os ensaios estão em `evidencias/photo-thresholds.json`.', '',
              '## Imagens e resultados', '', '| Arquivo | Origem | Etiqueta esperada / observada | Alvo esperado / detectado | Duração | Abrir na aplicação |', '|---|---|---|---|---|---|']
    for row in report['records']:
        duration = row['job'].get('result', {}).get('duration_seconds')
        lines.append(f"| [{row['file']}](../datasets/photos/{row['file']}) | {row['kind']} | {row['expected_state']} / {row['observed_state']} | {row['expected_target']} / {row['detected_target']} | {duration} s | [detalhe]({row['detail_url']}) |")
    lines += ['', '## Reproduzir', '', '```powershell', '.venv\\Scripts\\python -X utf8 -m scripts.evaluate_photos', '.venv\\Scripts\\python -X utf8 -m scripts.photo_thresholds', '.venv\\Scripts\\python -X utf8 -m scripts.photo_report', '.venv\\Scripts\\python -X utf8 -m scripts.photo_demo_test', '```', '',
              'As fotos estão incluídas no repositório; não é necessário baixá-las novamente para apresentar. Para refazer o download, `prepare_photo_dataset` usa API oficial, verifica licença e hash de arquivos existentes; `finalize_photo_dataset` reaplica as anotações visuais já registradas. As quatro imagens de IA estão salvas, e os prompts permitem solicitar nova geração, mas não garantem reprodução idêntica.', '',
              '## Aceitação e próxima etapa humana', '',
              'A pendência de reunir pelo menos 12 fotografias autorizadas foi atendida. A avaliação de etiquetas em fotos físicas continua pendente: montagens digitais não a substituem. [Coleta e ensaio](COLETA_E_ENSAIO_DO_GRUPO.md) inclui 12 cenários, comandos, registro de autoria e roteiro de 10–15 minutos; [etiquetas imprimíveis](ETIQUETAS_PARA_IMPRIMIR.html) estão prontas. Não se declara ensaio do grupo realizado nem aprovação do professor.']
    Path('docs/AVALIACAO_FOTOGRAFICA.md').write_text('\n'.join(lines)+'\n', encoding='utf-8')

if __name__ == '__main__': main()
