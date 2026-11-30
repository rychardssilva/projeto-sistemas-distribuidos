# Monitoramento ambiental com fotos e BME280

Esta especificação substitui o foco anterior em vasos etiquetados. O sistema relaciona fotografias do ambiente das plantas com temperatura do ar, umidade relativa do ar e pressão atmosférica, usando o local e o horário da captura.

O BME280 é a referência para as grandezas. O simulador não se conecta a hardware nem representa uma estação calibrada. A [Bosch](https://www.bosch-sensortec.com/en/products/environmental-sensors/humidity-sensors-bme280) informa pressão de 300 a 1100 hPa e temperatura de −40 a 85 °C. Umidade relativa é expressa em %. O contrato usa `pressure_hpa`; 1 hPa = 100 Pa. Um futuro adaptador de hardware deve conferir a unidade retornada pela biblioteca e converter uma única vez. Não há correção automática para nível do mar.

O cenário semanal usa temperatura aproximadamente entre 16,5 e 33,5 °C, umidade entre 35 e 90 % e pressão entre 995 e 1025 hPa. Temperatura, umidade e pressão são sorteadas dentro dessas faixas demonstrativas, sem uma sequência fixa por horário. No modo de intervalo fixo/tempo real, permanecem temperatura de 20 a 30 °C, umidade de 40 a 80 % e pressão de 990 a 1030 hPa. Essas faixas não são universais para todos os terrenos ou altitudes. Não há calibração nem modelo meteorológico validado.

## Fluxo

As leituras são armazenadas em nosso InfluxDB 2. A [conexão do sensor](CONEXAO_SENSOR.md) pode receber JSON HTTP, assinar MQTT ou aceitar escrita direta em um bucket local de entrada, normalizado pelo coletor. Consultar um InfluxDB remoto é uma alternativa, não um requisito. Simulações usam o banco local, com origem identificada. O MongoDB permanece para fotos e processamento; o transporte e acesso efetivos serão configurados na apresentação.

1. Preparar os cinco locais de demonstração, de `estufa-01` até `estufa-05`, pelo bootstrap.
2. Gerar leituras do simulador, com `site_id`, sensor, horário com fuso e as três grandezas.
3. Enviar foto original do mesmo local com captura EXIF; imagens de teste sem EXIF usam horário de cenário explicitamente identificado.
4. Associar a medição mais próxima do mesmo local em até 600 segundos (dez minutos); `capture_id` compartilhado tem prioridade somente dentro da janela.
5. Detectar cup, vase e potted plant com YOLOv8n; priorizar Tesseract 5.5.4 nos recortes desses objetos e tentar leitura geral da imagem quando não houver texto legível.
6. Consultar imagem, caixas, pontuações, texto reconhecido e condições ambientais da ocasião.

O processamento procura copo, vaso ou vaso com planta. Texto escrito no objeto é opcional. OCR vazio e ausência de detecção podem ser resultados válidos. YOLO não identifica qualquer objeto arbitrário ou doença; o modelo é limitado às classes aprendidas. O texto não é interpretado como instrução nem como medição do sensor.

## Contrato atual

`GET /api/medicoes/sites` lista locais. `POST /api/medicoes/readings` recebe `site_id`, `sensor_id`, `captured_at`, `temperature_c` (−40 a 85), `humidity_pct` (0 a 100), `pressure_hpa` (300 a 1100), `source` (`simulated` ou `simulated_scenario`) e `capture_id` opcional. Todos os números devem ser finitos. A chave de idempotência é obrigatória. Leituras antigas não recebem pressão inventada.

Upload aceita os cinco locais preparados e os locais personalizados cadastrados pelo operador. A API mantém temporariamente `vase_id` em metadados de fotos para compatibilidade de tarefas antigas. A interface usa local monitorado. Uma nova foto ambiental não é automaticamente associada a medições antigas de um vaso.

A nova versão é `scene-yolov8n-enhanced-ocr-v8`. Mantenha API e worker com a mesma configuração. Resultados anteriores são históricos e não são reescritos. As coleções temporais não são migradas destrutivamente.

A consulta por local também reconhece registros antigos que possuem somente `meta.vase_id`. Essa compatibilidade vale para listagem e associação temporal, inclusive por `capture_id`. Quando `meta.site_id` existe, ele tem prioridade: um campo antigo divergente não faz a medição pertencer a outro local. As fotos antigas conservam assim suas associações, e pressão ausente continua ausente.

## Atualizar instalação existente

Na pasta do projeto, confira em `.env` que `PIPELINE_VERSION=scene-yolov8n-enhanced-ocr-v8`. Então execute com Docker aberto:

```powershell
docker compose build
docker compose up -d mongodb seaweedfs auth measurements media analysis web nginx
python scripts/bootstrap.py
docker compose run --rm model-prepare
docker compose up -d analysis-worker
docker compose run --rm simulator
```

O simulador gera dez registros novos por execução na semana atual do Rio de Janeiro, de segunda a domingo. Sorteia de dois a cinco locais entre estufa-01 e estufa-05, garantindo pelo menos duas leituras por local no cenário padrão. Os horários iniciais são sorteados ao longo da semana; as leituras de cada local ficam separadas por intervalos aleatórios de um a quinze minutos para permitir curvas nos gráficos. Valores e quantidades por local também variam. Dias futuros pertencem a um cenário fictício. A semente é nova a cada execução; `--seed` é opcional para reproduzir um teste. Chaves bme280-week-v2 mantêm a idempotência nas tentativas de envio. `--preview` não grava. O comando não apaga os registros anteriores.

`--start DATA_COM_FUSO` seleciona o cenário de intervalo fixo, com cadência `--interval` (10 segundos por padrão). Nesse modo a pressão parte de 1013,25 hPa e varia até 0,05 hPa por leitura. As chaves antigas BME280 v3 são preservadas para compatibilidade. Quantidade e intervalo devem ser positivos, e o intervalo deve ser finito. Para usar horário atual:

```powershell
docker compose run --rm simulator python -m simulator.run --realtime --site estufa-01 --count 10 --interval 10
```

Não use `down -v`. O nome técnico Compose `sd-vasos` permanece para preservar os volumes existentes; ele não define o tema apresentado ao usuário.

## Tecnologias e limites

Flask/Jinja apresentam páginas e APIs; Authlib implementa OAuth; InfluxDB guarda séries temporais; MongoDB guarda metadados, resultados e tarefas; SeaweedFS guarda fotos por S3; SQLite guarda autenticação e sessões; Nginx encaminha requisições. YOLOv8n/PyTorch e Tesseract executam no worker CPU. Docker Compose organiza serviços e volumes.

O ambiente usa um host, uma réplica por componente e dados compartilhados pelo grupo. Não oferece alta disponibilidade nem isolamento por organização. A ingestão usa um processo escritor por serviço; aumentar réplicas exige revisar os controles de concorrência. Sessões usam cookies opacos e tokens no servidor. Instalação pública exige revisão de HTTPS e configuração.

O cadastro público permite somente leitor. O perfil operador é a administração e depende de concessão por outro operador na página **Usuários** ou pelo comando interno. A conta de operador pode escrever; leitor consulta. As contas iniciais são preparadas pelo bootstrap. O armazenamento e as análises têm estados separados, com tentativas e recuperação por lease. Não há transação distribuída entre MongoDB e S3.

A verificação atual está em [TESTES.md](TESTES.md). Resultados são locais, em `.local/verificacoes`; relatórios antigos permanecem no histórico do Git. Hardware, precisão de campo e ensaio humano precisam de validação própria.
