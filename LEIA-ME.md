# LEIA-ME — Instalar e usar o Observatório Ambiental

## O que ele faz

Relaciona fotos do ambiente das plantas com temperatura do ar, umidade relativa e pressão atmosférica pelo local e horário. As leituras são simuladas com referência no BME280. YOLOv8n identifica copos, vasos e vasos com planta. Tesseract 5.5.4 reconhece texto somente nos recortes desses objetos.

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
docker compose up -d mongodb seaweedfs auth measurements media analysis web nginx drive-importer
python scripts/bootstrap.py
docker compose run --rm model-prepare
docker compose up -d analysis-worker
docker compose run --rm simulator
Start-Process "http://127.0.0.1:8080"
```

`configure` gera credenciais privadas; `build` prepara os ambientes; `bootstrap` prepara contas, local e armazenamento; `prepare_model` baixa e confere o detector; o simulador envia as leituras. Esses comandos preservam dados existentes. Se algum falhar, corrija o erro antes de continuar.

Em instalação antiga, confira no `.env` que `PIPELINE_VERSION=scene-yolov8n-target-ocr-v4` antes de reconstruir e reiniciar. Não gere senhas novas sobre volumes antigos: o preparo preserva contas já existentes.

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

### Cadastro e administração do grupo

O cadastro público cria apenas contas de consulta. A conta `operador`, preparada pelo bootstrap, representa a administração do grupo. Para conceder escrita a outra conta já cadastrada, use o terminal na pasta do projeto:

```powershell
docker compose exec -T auth flask --app services.auth.app set-role nome.usuario --role operador
```

Para retirar a escrita:

```powershell
docker compose exec -T auth flask --app services.auth.app set-role nome.usuario --role leitor
```

O comando exige acesso ao Docker do grupo, revoga os tokens da conta e pede novo login. Não existe promoção pública pela tela de cadastro. Nesta atualização, contas antigas são preservadas; a escrita concedida pelo antigo cadastro público é retirada uma única vez, exceto da conta inicial `operador`. Novas concessões por comando são preservadas.

O login usa OAuth com PKCE e emite JWT assinado com validade de 15 minutos. A assinatura, emissor, audiência, expiração e revogação são verificados pelo Auth. JWT não é criptografia: suas informações de identificação e permissões são legíveis, sem incluir senhas. Tokens da versão anterior deixam de funcionar; entre novamente após atualizar.

Abra `.local/credentials.txt` para consultar as senhas das contas de demonstração. `operador` consulta, envia fotos e solicita análises; `leitor` consulta. O cadastro público cria somente leitores. A escrita é concedida pelo grupo, por comando interno. Todos compartilham os dados do grupo, sem área privada por pessoa. A senha de cada instalação é própria.

Nomes: 3–32 caracteres, começando por letra ou número, com letras sem acento, números, ponto, hífen ou sublinhado. Senhas: 12–128 caracteres, com confirmação. Se atingir o limite de tentativas, aguarde um minuto. Quando a sessão expirar, entre novamente.

Cada conta possui um ID UUID independente do nome de login. Ao atualizar uma instalação antiga sem esse ID, o Auth reinicia as contas antigas uma única vez; rode `python scripts/bootstrap.py` para recriar as contas iniciais e entre novamente. Contas criadas no esquema novo são preservadas nas próximas inicializações.

Para consultar os usuários locais, abra `.local/banco/usuarios.html`. O SQLite correspondente é `.local/banco/auth.sqlite`; selecione a tabela `users` e atualize a consulta no visualizador. A sincronização é Docker → pasta local; alterar o espelho não modifica o sistema. [Detalhes](docs/ESPELHO_DO_BANCO.md).

Copiar o código não transfere as contas, fotos enviadas ou medições deste PC. Esses dados ficam em volumes Docker.

## Medições e fotos

### Consultar uma data ou período

No menu **Consultar período**, selecione a data inicial e, se necessário, a final. Apenas a data inicial consulta aquele dia inteiro. A tela reúne medições, fotografias, leitura associada e resultados de visão, com paginação. O último dia é incluído por completo. As páginas Medições e Fotografias também oferecem esses calendários, sem exigir ISO ou fuso na interface.

### Enviar uma foto original

Use o JPEG original da câmera. Fotos próprias precisam conter `DateTimeOriginal` no EXIF; o sistema extrai automaticamente a captura e não permite substituí-la pelo campo manual. Capturas de tela e arquivos reenviados por aplicativos podem perder os metadados. Se a foto própria não tiver essa informação, o envio é recusado com orientação.

Para desenvolvimento, imagens marcadas como teste/reutilização podem usar data e hora de cenário quando não têm EXIF. Esse uso fica identificado e não substitui fotos próprias e dados reais na avaliação. Fotos antigas permanecem acessíveis com a identificação de registro anterior à extração automática.

YOLOv8n procura somente `cup`, `vase` e `potted plant`. O Tesseract 5.5.4 executa somente nos recortes desses objetos. Se não houver objeto-alvo, não há OCR. Se não houver texto confiável, a seção de texto não aparece. O processamento usa `scene-yolov8n-target-ocr-v4`; resultados antigos ficam no histórico.

O MongoDB e a simulação continuam disponíveis. Para consultar diretamente o InfluxDB 2 do professor, selecione MEASUREMENTS_SOURCE=influxdb. Não há importação para MongoDB. Configure o acesso e os nomes reais dos campos conforme [INFLUXDB.md](docs/INFLUXDB.md). O sistema não acessa automaticamente esse banco sem configuração.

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

Atualize a página para ver os registros. É possível repetir o ciclo de limpeza e preenchimento. Repetir o simulador acrescenta mais dez leituras novas; ele não apaga as anteriores. Para execução sem a pergunta interativa, use `python scripts/clear_measurements.py --yes`.

O cenário padrão tem 10 leituras em locais sorteados de `estufa-01` até `estufa-05`, com repetições por local, com horários variados ao longo da semana atual do Rio de Janeiro, de segunda a domingo. Os valores variam entre os registros; dias futuros fazem parte do cenário fictício. O comando envia tudo sem esperar os horários indicados. Para vincular uma foto, informe o local e o horário de uma leitura que aparece na tabela. Para fotos reaproveitadas, identifique a origem como reutilização no cenário.

Por padrão, cada execução gera um conjunto novo. Somente ao informar explicitamente `--seed 42`, a mesma semana e opções reproduzem as mesmas leituras sem duplicá-las; a limpeza é um comando separado. Use `docker compose run --rm simulator python -m simulator.run --preview` para visualizar o cenário sem gravar. Para fixar apenas uma estufa, acrescente `--site estufa-02`. Para um cenário de intervalo fixo, use `--start` com uma data ISO com fuso e `--interval` em segundos.

Para fotografar agora, gere leituras contemporâneas:

```powershell
docker compose run --rm simulator python -m simulator.run --realtime --site estufa-01 --count 10 --interval 10
```

Fotografe durante a execução e envie o JPEG original como operador, informando local e origem. A data e hora de foto própria vêm automaticamente do EXIF da câmera. O campo manual é somente para cenários de teste sem metadados. Aceita JPEG/PNG até 10 MiB e 20 MP. A busca associa a medição mais próxima em até 600 segundos (dez minutos), priorizando um identificador de captura compartilhado. As fotos não medem temperatura, umidade ou pressão e não diagnosticam plantas.

Operadores podem usar **Excluir foto** na lista ou **Excluir foto e análises** no detalhe. Após a confirmação, o arquivo e todos os resultados associados são removidos. Leitores podem consultar, mas não excluir. Se uma dependência estiver indisponível, tente excluir novamente quando o serviço voltar; uma foto em exclusão não aceita novas análises.

O conjunto opcional `datasets/photos` contém 12 fotos autorizadas e quatro adaptações por IA, com autores e licenças. Para enviá-lo automaticamente, prepare as ferramentas locais abaixo e execute `python -m scripts.evaluate_photos` usando o Python da `.venv`.

## Testes e manutenção — opcionais para o uso normal

### Testar no Bruno

A coleção está na pasta `bruno`. Com o sistema iniciado, gere um ambiente privado de tokens:

```powershell
.venv\Scripts\python -m scripts.bruno_env
```

O arquivo `.local/bruno/local.bru` pode ser importado como ambiente no Bruno. Ele contém tokens de curta duração e não deve ser publicado. Para executar pelo CLI, com Node.js/npm instalados como ferramentas opcionais:

```powershell
cd bruno
npx.cmd --yes @usebruno/cli@4.3.0 run --env-file ../.local/bruno/local.bru
cd ..
```

Regere o ambiente quando os tokens expirarem. Os testes da coleção verificam acessos permitidos e recusados, JWT, isolamento de aplicações, introspecção interna e período inválido, sem apagar dados reais.

### Relatório e diagramas

O [relatório técnico](docs/RELATORIO.md) explica o funcionamento atual e os pontos adiados. Os diagramas UML estão em [UML.puml](docs/UML.puml), com arquivos SVG de [casos de uso](docs/casos_de_uso.svg), [componentes](docs/componentes.svg) e [sequência](docs/sequencia_fotografia.svg). Não é preciso Java ou PlantUML para abrir os SVG no navegador.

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


## Fotos do celular e dashboard

Entre como operador e abra **Fotos do celular** para configurar o Google Drive, conectar a conta, escolher a pasta e definir o local das próximas fotos. Os locais reais podem ser cadastrados nessa página; as cinco estufas são exemplos da simulação. Depois, no celular, basta enviar o JPEG original para a pasta combinada. Não é necessário acessar o site pelo celular.

A preparação inicial no Google Cloud é feita pelo responsável pelo grupo. Siga o [guia do Google Drive](docs/GOOGLE_DRIVE.md). O importador permanece pausado até ser configurado e ativado; ainda é necessário autorizar uma conta Google real.

A **Visão geral** agora tem filtros por local e período, gráficos de temperatura, umidade e pressão, estatísticas, última leitura e fotos com o estado da associação e do processamento. Os alertas permanecem para depois.
