# Observatório Ambiental — Sistemas Distribuídos

Aplicação acadêmica Python para relacionar fotos de cenas e condições ambientais de plantas pelo local e horário. Simula as três grandezas do BME280: temperatura do ar (°C), umidade relativa (%) e pressão atmosférica (hPa). YOLO detecta objetos e Tesseract lê texto na imagem inteira, sem exigir etiquetas ou vasos.

Comece pelo [LEIA-ME](LEIA-ME.md). A [especificação atual](docs/MONITORAMENTO_AMBIENTAL.md) explica unidades, contratos, compatibilidade e atualização de uma instalação existente.

## Instalação

Docker Desktop Linux com Compose e Python 3.12. Internet na preparação inicial. Não exige sensor físico, GPU nem API paga. Execute na pasta do projeto:

```powershell
python scripts/configure.py
docker compose build
docker compose up -d mongodb seaweedfs auth measurements media analysis web nginx
python scripts/bootstrap.py
docker compose run --rm --no-deps analysis-worker python -m scripts.prepare_model
docker compose up -d analysis-worker
docker compose run --rm simulator
Start-Process "http://127.0.0.1:8080"
```

O simulador gera 120 leituras de `estufa-01` a cada 10 segundos, começando em 14/11/2026 às 15h −03:00. Os valores são demonstrativos, sem calibração física. Para fotografar com leituras contemporâneas:

```powershell
docker compose run --rm simulator python -m simulator.run --realtime --site estufa-01 --count 12 --interval 10
```

Contas `operador` e `leitor`: senhas em `.local/credentials.txt`. Cadastro permite escolher os dois perfis; todos compartilham os dados do grupo. O operador envia fotos e solicita análises. A associação usa o local e a medição mais próxima em até cinco segundos; um `capture_id` compartilhado tem prioridade com alerta de diferença temporal. OCR não mede condições ambientais nem diagnostica plantas.

## Uso diário

```powershell
docker compose up -d
docker compose stop
```

Não use `down -v` para desligar: remove volumes. O nome técnico `sd-vasos` é preservado para manter dados de instalações anteriores. Em `.env` existente, use `PIPELINE_VERSION=scene-yolo11n-ocr-v2` antes de reconstruir/reiniciar API e worker. A interface informa pressão não registrada em leituras antigas.

Usuários podem ser consultados em `.local/banco/usuarios.html`; o [espelho local](docs/ESPELHO_DO_BANCO.md) atualiza automaticamente. Não compartilhe `.env`, `.local`, bancos ou backups.

## Documentos

- [Terceira revisão e compatibilidade de registros antigos](docs/REVISAO_AMBIENTAL_03.md)

- [Segunda revisão geral e correção do simulador](docs/REVISAO_AMBIENTAL_02.md)

- [Revisão geral: correções e verificações](docs/REVISAO_AMBIENTAL.md)

- [Execução atual e BME280](docs/MONITORAMENTO_AMBIENTAL.md)
- [Arquivos e suas funções](docs/ARQUIVOS_E_FUNCIONAMENTO.md)
- [Backup e dependências](docs/DEPENDENCIAS_E_EXECUCAO.md)
- [Fontes e licenças](docs/FONTES.md)

Planos e evidências de vasos etiquetados são históricos. Fotos licenciadas permanecem exemplos de cenas, sem exigir etiquetas. O modelo pré-treinado pode falhar e só reconhece suas classes aprendidas. A validação de campo e o ensaio do grupo continuam necessários.

Código próprio AGPL-3.0-or-later, com auxílio de OpenAI Codex. Repositório privado; acesso local em http://127.0.0.1:8080, sem implantação externa.
