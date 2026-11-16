# Monitoramento ambiental com fotos e BME280

Esta especificação substitui o foco anterior em vasos etiquetados. O sistema relaciona fotografias do ambiente das plantas com temperatura do ar, umidade relativa do ar e pressão atmosférica, usando o local e o horário da captura.

O BME280 é a referência para as grandezas. O simulador não se conecta a hardware nem representa uma estação calibrada. A [Bosch](https://www.bosch-sensortec.com/en/products/environmental-sensors/humidity-sensors-bme280) informa pressão de 300 a 1100 hPa e temperatura de −40 a 85 °C. Umidade relativa é expressa em %. O contrato usa `pressure_hpa`; 1 hPa = 100 Pa. Um futuro adaptador de hardware deve conferir a unidade retornada pela biblioteca e converter uma única vez. Não há correção automática para nível do mar.

O cenário sintético usa temperatura entre 20 e 30 °C, umidade entre 40 e 80 % e pressão entre 990 e 1030 hPa. Essa pressão é uma escolha demonstrativa dentro da faixa do sensor, não uma faixa universal para todos os terrenos ou altitudes. Local, clima e altitude influenciam a pressão real. Os valores aleatórios não modelam evolução meteorológica nem precisão física.

## Fluxo

1. Preparar o local `estufa-01` pelo bootstrap.
2. Gerar leituras do simulador, com `site_id`, sensor, horário com fuso e as três grandezas.
3. Enviar JPEG/PNG do mesmo local, com horário real ou origem de cenário identificada.
4. Associar a medição mais próxima do mesmo local em até cinco segundos; `capture_id` compartilhado tem prioridade e mantém alerta temporal.
5. Executar YOLO para objetos das classes do modelo pré-treinado e Tesseract para qualquer texto encontrado na cena.
6. Consultar imagem, caixas, pontuações, texto reconhecido e condições ambientais da ocasião.

Não é obrigatório haver planta, vaso ou etiqueta. OCR vazio e ausência de detecção podem ser resultados válidos. YOLO não identifica qualquer objeto arbitrário ou doença; o modelo é limitado às classes aprendidas. O texto não é interpretado como instrução nem como medição do sensor.

## Contrato atual

`GET /api/medicoes/sites` lista locais. `POST /api/medicoes/readings` recebe `site_id`, `sensor_id`, `captured_at`, `temperature_c` (−40 a 85), `humidity_pct` (0 a 100), `pressure_hpa` (300 a 1100), `source` (`simulated` ou `simulated_scenario`) e `capture_id` opcional. Todos os números devem ser finitos. A chave de idempotência é obrigatória. Leituras antigas não recebem pressão inventada.

Upload usa `site_id=estufa-01`. A API mantém temporariamente `vase_id` em metadados de fotos para compatibilidade de tarefas antigas. A interface usa local monitorado. O armazenamento antigo permanece para consulta; uma nova foto ambiental não é automaticamente associada a medições antigas de um vaso.

A nova versão é `scene-yolo11n-ocr-v2`. Mantenha API e worker com a mesma configuração. Resultados anteriores são históricos e não são reescritos. As coleções temporais não são migradas destrutivamente.

A consulta por local também reconhece registros antigos que possuem somente `meta.vase_id`. Essa compatibilidade vale para listagem e associação temporal, inclusive por `capture_id`. Quando `meta.site_id` existe, ele tem prioridade: um campo antigo divergente não faz a medição pertencer a outro local. As fotos antigas conservam assim suas associações, e pressão ausente continua ausente.

## Atualizar instalação existente

Na pasta do projeto, confira em `.env` que `PIPELINE_VERSION=scene-yolo11n-ocr-v2`. Então execute com Docker aberto:

```powershell
docker compose build
docker compose up -d mongodb seaweedfs auth measurements media analysis web nginx
python scripts/bootstrap.py
docker compose run --rm --no-deps analysis-worker python -m scripts.prepare_model
docker compose up -d analysis-worker
docker compose run --rm simulator
```

O simulador gera 120 instantes de um local, separados por 10 segundos desde 14/11/2026 às 15h −03:00. A pressão parte de 1013,25 hPa, com passos de até 0,05 hPa por leitura e limites de 990 a 1030 hPa. O cenário padrão usa chaves BME280 v3; outros intervalos têm identificações próprias para evitar conflitos. Repetir um cenário mantém a idempotência. Quantidade e intervalo devem ser positivos, e o intervalo deve ser finito. Para usar horário atual:

```powershell
docker compose run --rm simulator python -m simulator.run --realtime --site estufa-01 --count 12 --interval 10
```

Não use `down -v`. O nome técnico Compose `sd-vasos` permanece para preservar os volumes existentes; ele não define o tema apresentado ao usuário.

## Documentação e evidências antigas

A suíte atual é `python -m scripts.review_suite`. A revisão geral adaptou os testes de API, falhas, recuperação e histórico de processamento para site_id e pressão. Os resultados da revisão ficam em evidencias/revisao-ambiental. Resultados de versões anteriores continuam históricos.

Planos, sprints e avaliações anteriores descrevem a versão com vasos/etiquetas. As fotos autorizadas continuam disponíveis como exemplos, mas métricas de correspondência de etiquetas não validam o novo OCR genérico. Roteiros de etiquetas e o HTML para imprimir são materiais históricos opcionais, não critérios de aceitação atuais. A aprovação atual requer fotos de cenas variadas, inspeção humana do texto e objetos e associação temporal correta. Não se exige acerto de 100%.

## Validação executada

40 testes locais aprovados; sete verificações ambientais via API aprovadas, incluindo limites de pressão, repetição idempotente e local distinto sem associação. O fluxo completo de login, upload, bytes privados e inferência YOLO/Tesseract passou em 19 verificações. Navegador Edge conferiu pressão na tabela, OCR genérico e apresentação móvel sem rolagem horizontal. Simulador concluiu 120 leituras ambientais. Evidências em `evidencias/ambiente/`, `evidencias/ambiente.json` e `evidencias/pytest.txt`. Não se declara validação do hardware BME280.
