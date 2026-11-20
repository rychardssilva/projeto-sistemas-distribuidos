# Observatório Ambiental — Sistemas Distribuídos

Aplicação acadêmica Python para relacionar fotos de cenas e condições ambientais de plantas pelo local e horário. Simula as três grandezas do BME280: temperatura do ar (°C), umidade relativa (%) e pressão atmosférica (hPa). YOLOv8n detecta copos, vasos e vasos com planta; Tesseract 5.5.4 lê texto somente nos recortes desses objetos. Fotos próprias usam a data EXIF da câmera.

Comece pelo [LEIA-ME](LEIA-ME.md). A [especificação atual](docs/MONITORAMENTO_AMBIENTAL.md) explica unidades, contratos, compatibilidade e atualização de uma instalação existente.

## Instalação

Docker Desktop Linux com Compose e Python 3.12. Internet na preparação inicial. Não exige sensor físico, GPU nem API paga. Execute na pasta do projeto:

```powershell
python scripts/configure.py
docker compose build
docker compose up -d mongodb seaweedfs auth measurements media analysis web nginx
python scripts/bootstrap.py
docker compose run --rm model-prepare
docker compose up -d analysis-worker
docker compose run --rm simulator
Start-Process "http://127.0.0.1:8080"
```

O simulador gera 10 leituras distribuídas pela semana atual do Rio de Janeiro (segunda a domingo), em horários variados e nos locais `estufa-01`, `estufa-02` e `estufa-03`. Inclui dias futuros como cenário fictício; não são medições reais. Repetir o comando na mesma semana não duplica o cenário. Os valores são demonstrativos, sem calibração física. Para fotografar com leituras contemporâneas:

```powershell
docker compose run --rm simulator python -m simulator.run --realtime --site estufa-01 --count 10 --interval 10
```

Contas `operador` e `leitor`: senhas em `.local/credentials.txt`. Cadastro público cria somente leitores; o grupo concede administração por comando interno. Todos compartilham os dados do grupo. O operador representa a administração, envia fotos e solicita análises. OAuth emite JWT assinado, válido por 15 minutos. A associação usa o local e a medição mais próxima em até 60 segundos (um minuto); um `capture_id` compartilhado tem prioridade com alerta de diferença temporal. OCR não mede condições ambientais nem diagnostica plantas.

## Uso diário

```powershell
docker compose up -d
docker compose stop
```

Não use `down -v` para desligar: remove volumes. O nome técnico `sd-vasos` é preservado para manter dados de instalações anteriores. Em `.env` existente, use `PIPELINE_VERSION=scene-yolov8n-target-ocr-v4` antes de reconstruir/reiniciar API e worker. A interface informa pressão não registrada em leituras antigas.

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
