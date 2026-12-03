# Observatório Ambiental — Sistemas Distribuídos

Aplicação acadêmica Python para relacionar fotos de cenas e condições ambientais de plantas pelo local e horário. Simula as três grandezas do BME280: temperatura do ar (°C), umidade relativa (%) e pressão atmosférica (hPa). YOLOv8n detecta copos, vasos e vasos com planta; Tesseract 5.5.4 prioriza os recortes desses objetos e, quando não encontra texto legível, tenta a imagem inteira e recortes gerais. Fotos próprias usam a data EXIF da câmera.

Comece pelo [LEIA-ME](LEIA-ME.md). A [especificação atual](docs/MONITORAMENTO_AMBIENTAL.md) explica unidades, contratos, compatibilidade e atualização de uma instalação existente.

Para o dia da banca, use o [roteiro de preparação e diagnóstico](docs/APRESENTACAO.md): acesso à VPS, campos, horários, EXIF e ensaio com envio de uma foto original.

A dashboard reúne gráficos, filtros e fotos associadas. Operadores podem configurar a entrada de originais pelo Google Drive e cadastrar locais pela interface; no celular, basta enviar a foto para a pasta combinada. O acesso Google precisa ser autorizado pelo grupo conforme o [guia](docs/GOOGLE_DRIVE.md). As leituras reais chegam ao nosso InfluxDB 2 por HTTP, MQTT ou escrita direta em um bucket de entrada; consultar um InfluxDB remoto continua como alternativa. A simulação permanece para desenvolvimento nesse mesmo banco, com origem identificada.

## Instalação

Docker Desktop Linux com Compose e Python 3.12. Internet na preparação inicial. Não exige sensor físico, GPU nem API paga. Execute na pasta do projeto:

```powershell
python scripts/configure.py
docker compose build
docker compose up -d mongodb influxdb seaweedfs auth measurements media analysis web nginx drive-importer sensor-collector
python scripts/bootstrap.py
docker compose run --rm model-prepare
docker compose up -d analysis-worker
docker compose run --rm simulator
Start-Process "http://127.0.0.1:8080"
```

O simulador gera 10 leituras distribuídas pela semana atual do Rio de Janeiro (segunda a domingo), em horários variados e em locais sorteados de `estufa-01` até `estufa-05`, com pelo menos duas leituras por local. Inclui dias futuros como cenário fictício; não são medições reais. Cada execução gera e acrescenta dez leituras novas, com locais, horários e valores sorteados novamente. Os valores são demonstrativos, sem calibração física. Para fotografar com leituras contemporâneas:

```powershell
docker compose run --rm simulator python -m simulator.run --realtime --site estufa-01 --count 10 --interval 10
```

Contas `operador` e `leitor`: senhas em `.local/credentials.txt`. Cadastro público cria somente leitores; o grupo concede administração pela página **Usuários**, acessível aos operadores, ou pelo comando interno. Todos compartilham os dados do grupo. O operador representa a administração, envia fotos e solicita análises. OAuth emite JWT assinado, válido por 15 minutos. A associação usa o local e a medição mais próxima em até 600 segundos (dez minutos); um `capture_id` compartilhado tem prioridade somente dentro da janela. OCR não mede condições ambientais nem diagnostica plantas.

## Uso diário

```powershell
docker compose up -d
docker compose stop
```

Não use `down -v` para desligar: remove volumes. O nome técnico `sd-vasos` é preservado para manter dados de instalações anteriores. Em `.env` existente, use `PIPELINE_VERSION=scene-yolov8n-enhanced-ocr-v8` antes de reconstruir/reiniciar API e worker. A interface informa pressão não registrada em leituras antigas.

Usuários podem ser consultados em `.local/banco/usuarios.html`; o [espelho local](docs/ESPELHO_DO_BANCO.md) atualiza automaticamente. Não compartilhe `.env`, `.local`, bancos ou backups.

## Estrutura e documentos

- `services/`, `common/`, `infra/`: aplicações e infraestrutura.
- `scripts/`: instalação, backup, avaliação de fotos e verificações atuais.
- `tests/`: testes de regressão e três imagens necessárias.
- `datasets/photos/`: fotos opcionais de demonstração com autoria e licença.
- `.local/`: configuração privada, espelho dos usuários e resultados locais de testes.
- [Instalação e operação](LEIA-ME.md)
- [Relatório técnico e ajustes do planejamento](docs/RELATORIO.md)
- [Diagramas UML](docs/UML.puml)
- [Especificação ambiental](docs/MONITORAMENTO_AMBIENTAL.md)
- [Conexão opcional com InfluxDB 2](docs/INFLUXDB.md)
- [Arquitetura, autenticação, APIs e checklist dos requisitos](docs/AUTENTICACAO_E_REQUISITOS.md)
- [API](docs/API.md), [espelho dos usuários](docs/ESPELHO_DO_BANCO.md)
- [Testes](docs/TESTES.md), [demonstração](docs/DEMONSTRACAO.md), [fontes e licenças](docs/FONTES.md)

Planos, sprints e relatórios de versões anteriores ficam no histórico do Git. Novos resultados de teste são salvos em `.local/verificacoes`.

Código próprio AGPL-3.0-or-later, com auxílio de OpenAI Codex. Repositório privado; acesso local em http://127.0.0.1:8080, sem implantação externa.


## Fotos do celular e dashboard

Entre como operador e abra **Fotos do celular** para configurar o Google Drive, conectar a conta, escolher a pasta e definir o local das próximas fotos. Os locais reais podem ser cadastrados nessa página; as cinco estufas são exemplos da simulação. Depois, no celular, basta enviar o JPEG original para a pasta combinada. Não é necessário acessar o site pelo celular.

A preparação inicial no Google Cloud é feita pelo responsável pelo grupo. Siga o [guia do Google Drive](docs/GOOGLE_DRIVE.md). O importador permanece pausado até ser configurado e ativado; ainda é necessário autorizar uma conta Google real.

A **Visão geral** agora tem filtros por local e período, gráficos de temperatura, umidade e pressão, estatísticas, última leitura e fotos com o estado da associação e do processamento. Os alertas permanecem para depois.

## Atualização de 29/11: sensor e OCR

As medições agora ficam no InfluxDB 2 OSS local. O `bootstrap` prepara a instalação atual. Somente ao atualizar uma instalação antiga com leituras no MongoDB, use `python scripts/bootstrap.py --migrate-legacy`; a migração preserva os originais e não é repetida. MongoDB permanece para fotos, resultados e Drive; SQLite e SeaweedFS continuam.

Na apresentação, escolha o transporte com `python -m scripts.configure_sensor`: HTTP, MQTT ou escrita no nosso InfluxDB. Consulte o [guia de conexão](docs/CONEXAO_SENSOR.md). Não é obrigatório existir um banco na VPS; `configure_vps` é somente a alternativa para consultar um InfluxDB remoto. Sem local informado pelo sensor, use **Local da demonstração** nas fotos. Para pausar as entradas, execute `python -m scripts.configure_sensor --pause` e desligue os serviços opcionais conforme o guia. A limpeza de medições apaga somente simulações.

O OCR v6 compara recortes, regiões de placas claras com correção de perspectiva, ampliações alternativas e modos do Tesseract. Seleciona uma tentativa por objeto, remove palavras sobrepostas e descarta fragmentos curtos isolados. Não completa palavras por adivinhação. O processador agenda automaticamente a versão atual para fotos prontas que ainda não a tenham. Resultados anteriores permanecem no histórico; não é preciso clicar em Solicitar análise.
## Conexão do sensor na apresentação

O InfluxDB das leituras é nosso. Para receber por HTTP, MQTT ou escrita direta no banco, consulte [Conectar o sensor](docs/CONEXAO_SENSOR.md). A consulta a um InfluxDB remoto continua disponível como alternativa.

Alertas ambientais: operadores definem limites por local e origem; leitores consultam as ocorrências. Veja [como configurar e testar](docs/ALERTAS.md). O serviço `alerts-worker` inicia junto do Compose, sem necessidade de deixar uma página aberta.

Para apresentar com fotos tiradas na hora, use o simulador `--demo` e os cenários de alerta descritos no [passo a passo atualizado](PASSO_A_PASSO.md). A simulação semanal e as conexões da VPS continuam disponíveis.
