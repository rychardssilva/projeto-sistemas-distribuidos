# LEIA-ME — Instalar e usar o Observatório Ambiental

## O que ele faz

Relaciona fotos do ambiente das plantas com temperatura do ar, umidade relativa e pressão atmosférica pelo local e horário. As leituras são simuladas com referência no BME280. YOLO detecta objetos e Tesseract reconhece textos na cena. Não é necessário fotografar vasos ou etiquetas.

## Programas necessários

| Programa | Finalidade |
|---|---|
| Docker Desktop com Compose e contêineres Linux | Executar os serviços e bancos. |
| Python 3.12 | Preparar a configuração e executar os scripts locais. |
| Navegador | Usar o site. |
| Git, opcional | Clonar e atualizar o repositório; um ZIP extraído também serve. |
| Edge, opcional | Somente para testes automatizados de navegador. |

Instale o Docker pela [documentação oficial](https://docs.docker.com/desktop/setup/install/windows-install/) e siga as orientações para WSL2/virtualização. Instale Python 3.12 e habilite o PATH. O ambiente validado é Windows de 64 bits com Docker Linux em x86-64. Foi usado um PC com cerca de 8 GB de RAM, sem homologar mínimo de desempenho ou disco.

Não é necessário instalar os bancos, Tesseract ou PyTorch no Windows. Não precisa de sensor físico, GPU, conta AWS ou chave de API de IA. Tenha internet na primeira preparação para baixar imagens e pesos; deixe espaço disponível no disco.

## Primeira instalação

Obtenha o projeto por ZIP e extraia tudo, ou clone o repositório privado com uma conta que tenha acesso:

```powershell
git clone https://github.com/rychardssilva/projeto-sistemas-distribuidos.git
cd projeto-sistemas-distribuidos
```

Abra o Docker Desktop e espere iniciar. Abra o PowerShell na pasta que contém `compose.yaml`. Para entrar nessa pasta pelo terminal, use `cd "CAMINHO DA PASTA"`. Confira:

```powershell
Test-Path compose.yaml
python --version
docker version
docker compose version
```

O primeiro comando deve mostrar True, o Python deve ser 3.12.x e o Docker deve mostrar cliente e servidor. Se `python` não funcionar mas `py -3.12` funcionar, use `py -3.12` nos comandos de preparação.

Execute um comando por vez e aguarde terminar:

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

`configure` gera credenciais privadas; `build` prepara os ambientes; `bootstrap` prepara contas, local e armazenamento; `prepare_model` baixa e confere o detector; o simulador envia as leituras. Esses comandos preservam dados existentes. Se algum falhar, corrija o erro antes de continuar.

Em instalação antiga, confira no `.env` que `PIPELINE_VERSION=scene-yolov8n-ocr-v3` antes de reconstruir e reiniciar. Não gere senhas novas sobre volumes antigos: o preparo preserva contas já existentes.

## Abrir nas próximas vezes

Com Docker Desktop aberto e terminal na pasta:

```powershell
docker compose up -d
Start-Process "http://127.0.0.1:8080"
```

Você também pode colar http://127.0.0.1:8080 na barra do navegador. Não digite o endereço sozinho no PowerShell: use `Start-Process`. O endereço funciona somente neste PC. Fechar o terminal não desliga o sistema.

Para parar preservando os dados:

```powershell
docker compose stop
```

Não use `docker compose down -v`: isso remove volumes. O grupo continua chamado `sd-vasos` no Docker para preservar os dados de instalações anteriores.

## Contas e dados

Abra `.local/credentials.txt` para consultar as senhas das contas de demonstração. `operador` consulta, envia fotos e solicita análises; `leitor` consulta. O cadastro permite escolher esses dois perfis. Todos compartilham os dados do grupo, sem área privada por pessoa. A senha de cada instalação é própria.

Nomes: 3–32 caracteres, começando por letra ou número, com letras sem acento, números, ponto, hífen ou sublinhado. Senhas: 12–128 caracteres, com confirmação. Se atingir o limite de tentativas, aguarde um minuto. Quando a sessão expirar, entre novamente.

Cada conta possui um ID UUID independente do nome de login. Ao atualizar uma instalação antiga sem esse ID, o Auth reinicia as contas antigas uma única vez; rode `python scripts/bootstrap.py` para recriar as contas iniciais e entre novamente. Contas criadas no esquema novo são preservadas nas próximas inicializações.

Para consultar os usuários locais, abra `.local/banco/usuarios.html`. O SQLite correspondente é `.local/banco/auth.sqlite`; selecione a tabela `users` e atualize a consulta no visualizador. A sincronização é Docker → pasta local; alterar o espelho não modifica o sistema. [Detalhes](docs/ESPELHO_DO_BANCO.md).

Copiar o código não transfere as contas, fotos enviadas ou medições deste PC. Esses dados ficam em volumes Docker.

## Medições e fotos

O MongoDB e a simulação continuam disponíveis. Para consultar e importar dados do InfluxDB 2 do professor, há um conector opcional, executado separadamente. Configure o acesso e os nomes reais dos campos conforme [INFLUXDB.md](docs/INFLUXDB.md). O sistema não acessa automaticamente esse banco sem configuração.

### Demonstrar as medições vazias e depois preencher

Encerre qualquer simulador em execução antes de limpar. No terminal, execute:

```powershell
python scripts/clear_measurements.py
```

Digite `LIMPAR` quando solicitado. O comando apaga todas as medições e os controles de ingestão, recria a coleção temporal e preserva usuários, locais, fotos e análises. A API de medições fica brevemente indisponível durante a operação. Atualize a página no navegador: a lista de medições estará vazia. Fotos e análises anteriores continuam aparecendo; fotos podem ficar sem medição correspondente até o cenário ser preenchido novamente.

Para adicionar novamente as 10 leituras de demonstração:

```powershell
docker compose run --rm simulator
```

Atualize a página para ver os registros. É possível repetir o ciclo de limpeza e preenchimento. Apenas repetir o simulador sem limpar não duplica as mesmas leituras. Para execução sem a pergunta interativa, use `python scripts/clear_measurements.py --yes`.

O cenário padrão tem 10 leituras em `estufa-01`, `estufa-02` e `estufa-03`, com horários variados ao longo da semana atual do Rio de Janeiro, de segunda a domingo. Os valores variam entre os registros; dias futuros fazem parte do cenário fictício. O comando envia tudo sem esperar os horários indicados. Para vincular uma foto, informe o local e o horário de uma leitura que aparece na tabela. Para fotos reaproveitadas, identifique a origem como reutilização no cenário.

Uma nova execução na mesma semana, com a mesma semente e opções, não duplica as leituras. Na semana seguinte, gera outro conjunto; a limpeza é um comando separado. Use `docker compose run --rm simulator python -m simulator.run --preview` para visualizar o cenário sem gravar. Para fixar apenas uma estufa, acrescente `--site estufa-02`. Para um cenário de intervalo fixo, use `--start` com uma data ISO com fuso e `--interval` em segundos.

Para fotografar agora, gere leituras contemporâneas:

```powershell
docker compose run --rm simulator python -m simulator.run --realtime --site estufa-01 --count 10 --interval 10
```

Fotografe durante a execução e envie como operador, informando local, origem e a data e hora no seletor da tela. A conversão para o formato interno é automática. Aceita JPEG/PNG até 10 MiB e 20 MP. A busca associa a medição mais próxima em até 60 segundos (um minuto), priorizando um identificador de captura compartilhado. As fotos não medem temperatura, umidade ou pressão e não diagnosticam plantas.

Operadores podem usar **Excluir foto** na lista ou **Excluir foto e análises** no detalhe. Após a confirmação, o arquivo e todos os resultados associados são removidos. Leitores podem consultar, mas não excluir. Se uma dependência estiver indisponível, tente excluir novamente quando o serviço voltar; uma foto em exclusão não aceita novas análises.

O conjunto opcional `datasets/photos` contém 12 fotos autorizadas e quatro adaptações por IA, com autores e licenças. Para enviá-lo automaticamente, prepare as ferramentas locais abaixo e execute `python -m scripts.evaluate_photos` usando o Python da `.venv`.

## Testes e manutenção — opcionais para o uso normal

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -X utf8 -m scripts.test_local
.venv\Scripts\python -X utf8 -m scripts.smoke
```

Não é necessário ativar a `.venv`: os comandos usam diretamente seu executável. Logs e capturas ficam em `.local/verificacoes`, fora do Git. [Guia de testes](docs/TESTES.md).

Para backup, usando o ambiente acima:

```powershell
.venv\Scripts\python -X utf8 -m scripts.backup backup
```

O comando pausa os escritores, exporta MongoDB, SQLite e fotos, e retoma os serviços. Guarda o backup privado em `backups/`. Para restaurar, use um projeto novo sem volumes, com configuração correspondente ao backup:

```powershell
.venv\Scripts\python -X utf8 -m scripts.backup restore --directory backups/SEU_BACKUP --project sd-restore-NOME_NOVO
```

A restauração confere hashes e contagens. Prepare os pesos do modelo no novo volume e evite conflito de porta antes de iniciar o projeto restaurado. Não sobrescreva a única cópia dos dados. Não compartilhe `.env`, `.local` ou backups.

## Se algo não funcionar

| Sintoma | O que conferir |
|---|---|
| Docker não conecta | Abra o Desktop, espere iniciar e confira virtualização/WSL. |
| Não encontra compose.yaml | Entre na pasta correta pelo terminal. |
| Site não abre | Execute `docker compose ps`, aguarde a inicialização e confira a porta 8080. |
| Porta ocupada | Identifique o programa em conflito. Alterar PORT também exige PUBLIC_URL e o callback OAuth correspondentes. |
| Modelo ausente | Repita o comando prepare_model da instalação e consulte os logs do worker. |
| Banco local parece antigo | Confira o caminho, feche e reabra o arquivo uma vez e atualize a tabela users. |
| Foto sem medição | Confira local, horário e fuso; fotos de hoje não encontram automaticamente leituras do cenário antigo. |
| OCR vazio ou objeto não detectado | Pode ser uma limitação do reconhecimento; confira a imagem e os resultados. |

Logs de diagnóstico:

```powershell
docker compose logs --tail 50 auth web nginx
docker compose logs --tail 100 analysis-worker
```

O reconhecimento pode errar; a coleta física e o ensaio do grupo continuam necessários. [Especificação e tecnologias](docs/MONITORAMENTO_AMBIENTAL.md), [API](docs/API.md), [fontes e licenças](docs/FONTES.md).
