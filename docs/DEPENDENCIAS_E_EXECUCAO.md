# Dependências e execução

Guia em construção. O estado dos testes está em STATUS.md; comandos abaixo correspondem à implementação, não constituem por si evidência de execução.

## Preparar no Windows

Docker Desktop com contêineres Linux e Compose; Git para versionamento. Python 3.12 é usado no host para preparação e testes. Os serviços, Tesseract e PyTorch executam nos contêineres. Internet é necessária para baixar imagens, pacotes e pesos antes da demonstração.

```powershell
python scripts/configure.py
docker compose build
docker compose up -d mongodb seaweedfs auth measurements media analysis web nginx
docker compose exec auth flask --app services.auth.app seed
docker compose exec measurements flask --app services.measurements.app seed
docker compose exec media flask --app services.media.app seed
docker compose exec analysis flask --app services.analysis.app seed
docker compose run --rm --no-deps analysis-worker python -m scripts.prepare_model
docker compose up -d analysis-worker
docker compose run --rm simulator
```

Acesse http://127.0.0.1:8080. Abra localmente `.local/credentials.txt` para obter as senhas de `operador` e `leitor`; não envie esse arquivo ao GitHub ou ao chat. O script preserva configuração existente. Depois de alterar uma senha em .env, seeds não sobrescrevem contas existentes.

## Operação

```powershell
docker compose ps
docker compose logs --tail 100 analysis-worker
docker compose stop
docker compose start
docker compose exec media flask --app services.media.app reconcile
```

Não use `down -v`: ele apaga os dados. Somente Nginx publica porta no loopback. Bancos e S3 ficam na rede Docker. HTTP sem TLS é restrito à demonstração local.

## Desenvolvimento e testes

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m pytest -q
```

Dependências diretas fixadas em requirements.txt e services/analysis/requirements.txt; PyTorch CPU e pacotes Debian no Dockerfile. Inventários resolvidos serão registrados após validar os builds. Não há mínimo de RAM/desempenho homologado; consulte AMBIENTE.md para a máquina realmente testada.

## Fluxo

Web usa Authorization Code com PKCE S256, auth autentica usuários e emite token opaco. Tokens e estado ficam em SQLite no servidor. Cada API consulta introspecção por HTTP e verifica recurso/escopo. Simulador usa Client Credentials apenas para escrita de medições. Worker usa Client Credentials apenas para ler fotos. Dados são compartilhados por um grupo.

Measurements possui vasos, time series e controles de ingestão; media possui metadados e objetos S3 privados; analysis possui tarefas e resultados. Web consulta apenas APIs. Auth e web têm volumes SQLite distintos.

O upload salva a foto antes de criar tarefa. Falha na análise não apaga a foto. Worker mantém lease renovável e até três tentativas, executa YOLO11n CPU e Tesseract por+eng e persiste os resultados. O OCR não muda o vaso cadastrado. Correlação procura capture_id e depois a medição mais próxima do mesmo vaso em cinco segundos inclusivos; empate favorece a anterior.
