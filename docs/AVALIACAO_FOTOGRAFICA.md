> Escopo atual: BME280 simulado, pressão em hPa e análise de cenas. Consulte [a especificação atual](MONITORAMENTO_AMBIENTAL.md). Critérios anteriores de etiquetas são históricos.

# Avaliação fotográfica e material de demonstração

15/11/2026. Conjunto: **12 fotografias autorizadas + 4 adaptações por IA**, além das 12 fixtures sintéticas anteriores. As 16 imagens foram processadas por OAuth/APIs, S3 privado, MongoDB, YOLO11n e Tesseract reais em tarefas novas.

Fontes, autores, licenças, hashes, expectativas e prompts: [manifesto](../datasets/photos/manifest.json) e [atribuições](../datasets/photos/README.md). Originais 05/06/07: CC BY-SA 4.0; demais fontes: CC0. As adaptações usam apenas fontes CC0. O cenário tem horário simulado, não captura contemporânea.

## Resultados separados

| Grupo | Execuções técnicas | Estados de etiqueta corretos | TP / FN / FP / TN | Excluídos por incerteza |
|---|---|---|---|---|
| authorized_photo | 12/12 | 12/12 | 5 / 2 / 0 / 4 | 1 |
| digitally_edited | 4/4 | 3/4 | 2 / 2 / 0 / 0 | 0 |

**Interpretação:** nas 12 fotos originais não existe etiqueta VASO física. Acertar 12/12 estados ilegível significa não inventar esse padrão, não ler corretamente 12 etiquetas. Nas quatro montagens, 3/4 estados coincidiram; edited-02 possui VASO 02 visível, mas o OCR não o leu. Esse erro continua salvo e visível.

A presença do objeto é a detecção de pelo menos uma classe vase ou potted plant. Nas fotos originais, 5/7 positivos claros foram detectados e 4/4 negativos não tiveram alvo detectado. photo-06 tem recipiente encoberto/incerto e não entra nessa métrica. Não há anotações de caixas, portanto não se calcula mAP. Trata-se de amostra pequena por conveniência, sem estimativa de generalização.

## Comparação exploratória de limiares

| Limiar | Fotos: TP/FN/FP/TN | Editadas: TP/FN/FP/TN |
|---|---|---|
| 0.1 | 5/2/0/4 | 2/2/0/0 |
| 0.25 | 5/2/0/4 | 2/2/0/0 |
| 0.4 | 5/2/0/4 | 2/2/0/0 |
| 0.6 | 5/2/0/4 | 2/2/0/0 |

Mantido limiar **0,25**: os quatro valores ensaiados tiveram a mesma classificação de presença nesta amostra. Não houve treinamento nem alteração dos pesos/pipeline. A comparação usa a mesma amostra e não é calibração independente de campo. Detecções e confianças de todos os ensaios estão em `evidencias/photo-thresholds.json`.

## Imagens e resultados

| Arquivo | Origem | Etiqueta esperada / observada | Alvo esperado / detectado | Duração | Abrir na aplicação |
|---|---|---|---|---|---|
| [photo-01.jpg](../datasets/photos/photo-01.jpg) | authorized_photo | ilegível / ilegível | True / False | 0.93 s | [detalhe](http://127.0.0.1:8080/images/52be0786-38c6-480b-ae52-254002735609) |
| [photo-02.jpg](../datasets/photos/photo-02.jpg) | authorized_photo | ilegível / ilegível | True / False | 0.716 s | [detalhe](http://127.0.0.1:8080/images/694c7661-c28f-43c5-8200-4d30edca6f57) |
| [photo-03.jpg](../datasets/photos/photo-03.jpg) | authorized_photo | ilegível / ilegível | True / True | 0.807 s | [detalhe](http://127.0.0.1:8080/images/b88a76b9-5dc6-427f-9fd6-a9489526f0e4) |
| [photo-04.jpg](../datasets/photos/photo-04.jpg) | authorized_photo | ilegível / ilegível | True / True | 1.239 s | [detalhe](http://127.0.0.1:8080/images/0d05abad-5efa-44ee-84b7-57861e4fc0e4) |
| [photo-05.jpg](../datasets/photos/photo-05.jpg) | authorized_photo | ilegível / ilegível | True / True | 0.61 s | [detalhe](http://127.0.0.1:8080/images/c6d1e8af-ca12-4542-9bcc-842f882b665e) |
| [photo-06.jpg](../datasets/photos/photo-06.jpg) | authorized_photo | ilegível / ilegível | None / False | 1.655 s | [detalhe](http://127.0.0.1:8080/images/cb91c127-6c28-47c3-84db-ea9064cab5df) |
| [photo-07.jpg](../datasets/photos/photo-07.jpg) | authorized_photo | ilegível / ilegível | True / True | 1.319 s | [detalhe](http://127.0.0.1:8080/images/9550cf35-c45d-4d78-8442-2de2a23c3ca8) |
| [photo-08.jpg](../datasets/photos/photo-08.jpg) | authorized_photo | ilegível / ilegível | True / True | 0.854 s | [detalhe](http://127.0.0.1:8080/images/94f0eb27-d24b-4ed4-9d00-7c3ac6a0855d) |
| [photo-09.jpg](../datasets/photos/photo-09.jpg) | authorized_photo | ilegível / ilegível | False / False | 1.39 s | [detalhe](http://127.0.0.1:8080/images/39e6b975-ac83-42b9-8837-7dd862438639) |
| [photo-10.jpg](../datasets/photos/photo-10.jpg) | authorized_photo | ilegível / ilegível | False / False | 0.822 s | [detalhe](http://127.0.0.1:8080/images/c164b1b2-b825-4176-b8a6-52cdf9e88097) |
| [photo-11.jpg](../datasets/photos/photo-11.jpg) | authorized_photo | ilegível / ilegível | False / False | 0.549 s | [detalhe](http://127.0.0.1:8080/images/2a31a8d7-205f-4366-a9ca-38ffaa83db61) |
| [photo-12.jpg](../datasets/photos/photo-12.jpg) | authorized_photo | ilegível / ilegível | False / False | 1.001 s | [detalhe](http://127.0.0.1:8080/images/4adeafa4-de02-4d4b-a071-ab8758741d0f) |
| [edited-01.png](../datasets/photos/edited-01.png) | digitally_edited | corresponde / corresponde | True / False | 1.188 s | [detalhe](http://127.0.0.1:8080/images/b464bd2a-4633-4a78-8344-871b18c31543) |
| [edited-02.png](../datasets/photos/edited-02.png) | digitally_edited | diverge / ilegível | True / False | 0.705 s | [detalhe](http://127.0.0.1:8080/images/14c9be0d-f3e8-45b0-bcbf-750d5918a02e) |
| [edited-03.png](../datasets/photos/edited-03.png) | digitally_edited | ambíguo / ambíguo | True / True | 0.57 s | [detalhe](http://127.0.0.1:8080/images/3f6e4721-2a2f-4f48-841a-1974ea9a9f5f) |
| [edited-04.png](../datasets/photos/edited-04.png) | digitally_edited | ilegível / ilegível | True / True | 0.807 s | [detalhe](http://127.0.0.1:8080/images/664bdc78-8f5b-42b9-80b2-d119f6f3daaf) |

## Reproduzir

```powershell
.venv\Scripts\python -X utf8 -m scripts.evaluate_photos
.venv\Scripts\python -X utf8 -m scripts.photo_thresholds
.venv\Scripts\python -X utf8 -m scripts.photo_report
.venv\Scripts\python -X utf8 -m scripts.photo_demo_test
```

As fotos estão incluídas no repositório; não é necessário baixá-las novamente para apresentar. Para refazer o download, `prepare_photo_dataset` usa API oficial, verifica licença e hash de arquivos existentes; `finalize_photo_dataset` reaplica as anotações visuais já registradas. As quatro imagens de IA estão salvas, e os prompts permitem solicitar nova geração, mas não garantem reprodução idêntica.

## Aceitação e próxima etapa humana

A pendência de reunir pelo menos 12 fotografias autorizadas foi atendida. A avaliação de etiquetas em fotos físicas continua pendente: montagens digitais não a substituem. [Coleta e ensaio](COLETA_E_ENSAIO_DO_GRUPO.md) inclui 12 cenários, comandos, registro de autoria e roteiro de 10–15 minutos; [etiquetas imprimíveis](ETIQUETAS_PARA_IMPRIMIR.html) estão prontas. Não se declara ensaio do grupo realizado nem aprovação do professor.
