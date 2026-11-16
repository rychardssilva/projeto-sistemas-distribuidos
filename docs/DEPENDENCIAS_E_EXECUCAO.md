> Escopo atual: BME280 simulado, pressão em hPa e análise de cenas. Consulte [a especificação atual](MONITORAMENTO_AMBIENTAL.md). Critérios anteriores de etiquetas são históricos.

# Dependências e execução

## Fotografias autorizadas e montagens de teste

O conjunto `datasets/photos` já acompanha o projeto: 12 fotos autorizadas e 4 adaptações por IA, com atribuições/licenças/hash/prompts. Não é necessário acesso à internet para usá-lo após a preparação do ambiente. `source=digitally_edited` mostra a origem artificial das etiquetas na interface. Dependências existentes (Requests, Pillow, Playwright, Ultralytics/Tesseract) foram reutilizadas; não foram adicionados pacotes.

```powershell
.venv\Scripts\python -X utf8 -m scripts.evaluate_photos
.venv\Scripts\python -X utf8 -m scripts.photo_thresholds
.venv\Scripts\python -X utf8 -m scripts.photo_report
.venv\Scripts\python -X utf8 -m scripts.photo_demo_test
```

A avaliação cria novas tarefas reais e reporta erros de reconhecimento; não exige 100% de acerto em fotografias. Falha técnica retorna erro. A comparação de limiares usa os pesos já existentes no worker, sem download ou mudança da configuração de produção. Guia humano e etiquetas imprimíveis: COLETA_E_ENSAIO_DO_GRUPO.md. Resultados e limites: AVALIACAO_FOTOGRAFICA.md.

Para guardar uma nova rodada sem sobrescrever a anterior: `.venv\Scripts\python -X utf8 -m scripts.review_suite --output docs/evidencias/revisao-02`. A avaliação nessa revisão usa `--fresh`, criando 12 novas fotos/tarefas sintéticas e executando inferência novamente; resultados antigos são preservados. Retorno diferente de zero indica falha da suíte ou divergência das fixtures esperadas.

Revisão técnica adicional: [REVISAO_E_CORRECOES.md](https://github.com/rychardssilva/projeto-sistemas-distribuidos/blob/8e2d2fb/docs/REVISAO_E_CORRECOES.md). Com o sistema preparado e iniciado, `.venv\Scripts\python -X utf8 -m scripts.review_suite` executa as suítes locais, HTTP, navegador e interrupção/recuperação de serviços em sequência. Os testes de falha causam indisponibilidade temporária somente neste projeto; evidências ficam em `docs/evidencias/revisao/`. Nenhuma dependência nova foi acrescentada pelas correções.

O estado dos testes está em TESTES.md e no relatório final; comandos documentados não constituem por si evidência de execução. Dependências diretas e transitivas dos contêineres estão fixadas em requirements-base.lock e requirements-vision.lock, obtidas dos ambientes instalados e testados.

## Preparar no Windows

Docker Desktop com contêineres Linux e Compose; Git para versionamento. Python 3.12 é usado no host para preparação e testes. Os serviços, Tesseract e PyTorch executam nos contêineres. Internet é necessária para baixar imagens, pacotes e pesos antes da demonstração.

```powershell
python scripts/configure.py
docker compose build
docker compose up -d mongodb seaweedfs auth measurements media analysis web nginx
python scripts/bootstrap.py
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
docker compose exec media flask --app services.media.app reconcile --dry-run
```

Não use `down -v`: ele apaga os dados. Somente Nginx publica porta no loopback. Bancos e S3 ficam na rede Docker. HTTP sem TLS é restrito à demonstração local.

## Desenvolvimento e testes

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python scripts/test_local.py
```

Dependências diretas declaradas em requirements.txt e services/analysis/requirements.txt; a instalação Docker usa locks completos. PyTorch CPU e pacotes Debian estão no Dockerfile. Inventários reais estão em docs/evidencias. Não há mínimo de RAM/desempenho homologado; consulte AMBIENTE.md para a máquina realmente testada.

## Fluxo

Web usa Authorization Code com PKCE S256, auth autentica usuários e emite token opaco. Tokens e estado ficam em SQLite no servidor. Cada API consulta introspecção por HTTP e verifica recurso/escopo. Simulador usa Client Credentials apenas para escrita de medições. Worker usa Client Credentials apenas para ler fotos. Dados são compartilhados por um grupo.

Measurements possui vasos, time series e controles de ingestão; media possui metadados e objetos S3 privados; analysis possui tarefas e resultados. Web consulta apenas APIs. Auth e web têm volumes SQLite distintos.

O upload salva a foto antes de criar tarefa. Falha na análise não apaga a foto. Worker mantém lease renovável e até três tentativas, executa YOLO11n CPU e Tesseract por+eng e persiste os resultados. O OCR não muda o vaso cadastrado. Correlação procura capture_id e depois a medição mais próxima do mesmo vaso em cinco segundos inclusivos; empate favorece a anterior.

## Inventário e requisitos observados

| Grupo | Versão / registro | Onde / finalidade |
|---|---|---|
| Python | 3.12.10 | Host para scripts; contêineres para serviços |
| Flask, Authlib | 3.1.2, 1.6.5 | Serviços HTTP e OAuth real |
| PyMongo, boto3 | 4.15.4, 1.40.72 | MongoDB e S3 |
| Pillow, Requests, Gunicorn | 12.0.0, 2.32.5, 23.0.0 | Imagens, HTTP e WSGI |
| Ultralytics, pytesseract | 8.3.228, 0.3.13 | Somente worker |
| PyTorch, torchvision | 2.9.1+cpu, 0.24.1+cpu | Pesos e operadores CPU; índice oficial PyTorch |
| MongoDB, SeaweedFS, Nginx | 8.0.16, 3.97, 1.28.0-alpine | Imagens com tags fixadas; digests em evidencias/docker-images.json |
| Runtime base | python:3.12.10-slim-bookworm | Digest observado fd95fa221297a88e1cf49c55ec1828edd7c5a428187e67b5d1805692d11588db |
| Tesseract, idiomas e bibliotecas Debian | evidencias/worker-debian-packages.txt | Mecanismo real e eng/por/osd; versões de pacotes efetivamente instaladas |
| Transitividade Python | requirements-base.lock, requirements-vision.lock | Resolução completa; imagens de API não contêm PyTorch |
| pytest, Playwright | 8.4.2, 1.56.0 | Desenvolvimento host; Playwright usa Edge instalado para verificação visual |
| Modelo YOLO11n | assets v8.3.0, 5.613.764 bytes | SHA-256 0ebbc80d4a7680d14987a577cd21342b65ecfd94632bd9a8da63ae6417644ee1 |

URLs, autores e licenças em FONTES.md e inventários de pacotes. `python -m scripts.inventory` (com o ambiente virtual ativo ou usando `.venv\Scripts\python`) refaz o inventário dos contêineres. Não atualize locks automaticamente durante uma apresentação. Após alterações de dependência, reconstrua imagens e repita testes.

A máquina testada tem aproximadamente 8 GB de RAM física; Docker reportou limite de 3,659 GiB na medição. Isso descreve o ambiente, não um mínimo garantido. A captura pontual de uso por contêiner está em evidencias/resources.txt; consumo durante build/inferência varia. Não foi homologado mínimo de disco. Docker armazena imagens, volumes e cache em seu disco virtual; confirme espaço com `docker system df` antes de baixar dependências. A virtualização/WSL2 deve estar habilitada para Docker Desktop Linux no Windows. Não é necessário instalar Tesseract nem GPU no host.

## Configuração efetiva

`scripts/configure.py` gera segredos aleatórios de 48 caracteres hexadecimais e grava `.env`, `.local/s3.json` e `.local/credentials.txt`. Todos são ignorados pelo Git. O arquivo `.env.example` não contém credenciais reais. Não rode configure esperando trocar senhas de volumes já criados: ele preserva arquivos e seeds usam insert-if-absent.

| Variável | Finalidade / serviço | Padrão ou obrigatoriedade |
|---|---|---|
| PUBLIC_URL | URL do navegador e callback OAuth exato | http://127.0.0.1:8080 |
| PORT | Única porta publicada pelo Nginx em 127.0.0.1 | 8080 |
| AUTH_SECRET, WEB_SECRET | Segredos Flask | Gerados; obrigatórios |
| WEB_CLIENT_SECRET | Cliente confidencial web | Gerado |
| SIMULATOR_SECRET | Client Credentials de escrita em medições | Gerado |
| WORKER_SECRET | Client Credentials para leitura de mídia | Gerado |
| MEASUREMENTS_SECRET, MEDIA_SECRET, ANALYSIS_SECRET | Introspecção das APIs | Gerados, um por API |
| MONGO_ROOT_PASSWORD | Preparação administrativa e backup | Gerado, somente MongoDB |
| MEASUREMENTS_DB_PASSWORD, MEDIA_DB_PASSWORD, ANALYSIS_DB_PASSWORD | Usuários limitados aos respectivos bancos | Gerados |
| S3_ACCESS_KEY, S3_SECRET_KEY | Credencial privada media/backup | Gerados; JSON S3 deve corresponder |
| OPERATOR_PASSWORD, READER_PASSWORD | Seeds dos dois usuários | Geradas, consulta local em credentials.txt |
| MATCH_WINDOW_SECONDS | Associação temporal | 5, API aceita janela de 0 a 60 |
| PIPELINE_VERSION | Histórico e deduplicação da análise | yolo11n-ocr-v1 |
| YOLO_CONFIDENCE | Limiar do detector | 0.25, valor de ensaio e não calibrado estatisticamente |
| AUTH_URL | URL interna de token/introspecção | Compose define http://auth:8000 |
| MONGO_URI | URI privada de cada serviço | Compose monta com usuário específico |
| S3_ENDPOINT, S3_BUCKET | Endpoint e bucket no código | http://seaweedfs:8333, photos |
| YOLO_MODEL | Caminho no volume do worker | /models/yolo11n.pt |
| AUTH_DB, WEB_DB | SQLite privados | /data/auth.sqlite, /data/web.sqlite |
| AUTHLIB_INSECURE_TRANSPORT | Permite HTTP no OAuth local | 1 apenas no auth local |

Ao alterar pesos, limiar, pré-processamento ou idiomas, mude PIPELINE_VERSION junto e reconstrua/reinicie API e worker. Uma versão nova cria outra tarefa; a anterior permanece consultável. Não use uma versão inventada apenas no POST, pois a API aceita somente a configuração efetivamente disponível.

Volumes Compose: mongo, seaweed, auth, web e models. SQLite auth possui também arquivo de sessões. Credenciais não ficam nos cookies; resultados/fotos ficam nos volumes, nunca em diretório público do web. O armazenamento do filer é explicitamente `/data/filerldb2` no volume SeaweedFS.

## Simulação e uso

```powershell
docker compose run --rm simulator python -m simulator.run --count 120 --seed 42 --start 2026-11-14T15:00:00-03:00
docker compose run --rm simulator python -m simulator.run --realtime --vase 01 --count 12 --interval 10
.venv\Scripts\python -X utf8 -m scripts.evaluate
.venv\Scripts\python -X utf8 -m scripts.real_photo_test
```

Repetir o cenário com mesma seed/horários reusa capture_id e chave; não duplica as 120 leituras. Mudar seed/horário cria outro cenário. A temperatura de ensaio fica entre −50 e 100 °C, umidade relativa entre 0 e 100 %. O gerador padrão usa 20–30 °C e 40–80 %.

As fotos do manifesto sintético já estão versionadas. A foto CC0 tem origem própria registrada em real-photo-manifest.json; não é foto do grupo. Avaliação acadêmica requer acrescentar as 12 fotos físicas previstas. Campos de timestamp das fotos reutilizadas são relógio do cenário, não alegação de captura naquele instante.

## Testes e diagnóstico

```powershell
.venv\Scripts\python scripts/test_local.py
.venv\Scripts\python -X utf8 -m scripts.smoke
.venv\Scripts\python -X utf8 -m scripts.browser_test
.venv\Scripts\python -X utf8 -m scripts.internal_checks
.venv\Scripts\python -X utf8 -m scripts.failure_tests
.venv\Scripts\python -X utf8 -m scripts.recovery_tests
```

Os dois últimos comandos interrompem temporariamente serviços deste projeto e os retomam. Não execute durante uma apresentação ativa. `test_local.py` usa pasta temporária exclusiva porque a troca de usuário sandbox/host no Windows causou conflitos de permissão em caches antigos do pytest; não apaga esses caches.

| Sintoma | Diagnóstico e ação |
|---|---|
| Docker não responde | `docker version`; iniciar Docker Desktop Linux e verificar WSL/virtualização |
| Build lento/sem espaço | `docker system df`, recursos do Desktop; não remover volumes para liberar espaço sem backup |
| Porta ocupada | Alterar PORT e PUBLIC_URL juntos; cliente OAuth existente preserva callback, então requer migração administrativa ou projeto novo |
| GitHub indisponível | `gh auth status`; autenticar com `gh auth login`, sem enviar token no chat |
| Callback/estado inválido | Retornar ao início e entrar novamente; verificar PUBLIC_URL idêntica à URI registrada |
| 401 / sessão expirada | Novo login; não há refresh token no MVP |
| 403 | Verificar perfil e escopos; leitor deve usar acesso de leitura |
| 503 de auth | `docker compose logs --tail 50 auth`; chamadas negam acesso enquanto auth estiver indisponível |
| Upload 503 | Verificar SeaweedFS e `media /health/ready`; aguardar prontidão e repetir a mesma chave; volume.max=10 comporta alocação inicial |
| Foto em failed/uploading | `docker compose exec media flask --app services.media.app reconcile`; promove somente após conferir hash; órfãos preservados |
| 502 após recriação | Aguardar resolução DNS do Nginx (10 s); `docker compose logs --tail 30 nginx` |
| OCR vazio / sem detecção | Pode ser resultado válido; conferir contraste, etiqueta, ângulo e limiar; não alterar resultado persistido |
| Worker reiniciando | `docker compose logs --tail 60 analysis-worker`; conferir pesos preparados e idiomas com `tesseract --list-langs` no contêiner |
| Tarefa running após queda | Lease vence em 45 s e outro processamento assume; após três tentativas fica failed |
| Timestamp rejeitado | Incluir offset, por exemplo −03:00; não usar horário local sem fuso |
| Foto sem medição | Mesmo vaso e janela inclusiva de 5 s; capture_id divergente no tempo gera alerta explícito |

## Backup e restauração

```powershell
.venv\Scripts\python -X utf8 -m scripts.backup backup
.venv\Scripts\python -X utf8 -m scripts.backup restore --directory backups/SEU_BACKUP --project sd-restore-NOME_NOVO
```

O backup para Nginx, APIs, auth/web e worker, exporta MongoDB, copia SQLite fechado e baixa objetos S3 com manifesto SHA-256. Inclui configuração em `private/` dentro do backup local ignorado; proteja esse diretório como credencial. Recomeça os serviços ao terminar, inclusive em caso de erro.

Healthchecks das APIs distinguem processo (`/health/live`) de prontidão (`/health/ready`). Worker verifica processo Python, MongoDB e arquivo dos pesos. Uma dependência indisponível pode marcar o contêiner unhealthy, mas Docker Compose não reinicia por esse estado sozinho; o worker usa leases/retentativas para recuperação.

Restauração recusa projetos que já tenham volumes. Verifica hashes antes de importar e exige configuração local correspondente ao backup. Aguarda autenticação e usuários MongoDB, importa bancos de domínio, copia SQLite e objetos e compara contagens e hashes. Não sobrescreve os volumes originais. Na primeira tentativa foi encontrado erro de prontidão do MongoDB durante inicialização; a espera autenticada foi corrigida e nova restauração validou o procedimento.

Depois de restaurar, inicie o projeto novo em porta diferente ou pare o ambiente original para evitar conflito. Prepare ou copie os pesos no novo volume models antes de subir o worker; pesos não são dados de usuário e podem ser baixados novamente com hash validado. Os volumes de validação foram preservados e seus contêineres parados; não são a cópia primária.

## Preparação sem internet e atualização

Antes da apresentação, execute builds, baixe pesos e confirme idiomas. A rede interna opcional em compose.offline.yaml bloqueia saída externa dos serviços. O ensaio automatizado de clone limpo usa imagens/pesos previamente preparados: `.venv\Scripts\python -X utf8 -m scripts.offline_reproduction`. Ele para temporariamente o projeto original para poupar RAM, usa outro projeto/volumes e retoma o original. Consulte a evidência de execução antes de alegar validação offline.

Para atualizar: backup, revisão de versões/fontes, build, subir serviços, seeds idempotentes se necessários, smoke e avaliação. Preservar dados e histórico. Não há comando automático de reset destrutivo na entrega.
