> Escopo atual: BME280 simulado, pressão em hPa e análise de cenas. Consulte [a especificação atual](docs/MONITORAMENTO_AMBIENTAL.md). Critérios anteriores de etiquetas são históricos.

# LEIA-ME — Como instalar e usar o Observatório Ambiental

Este guia explica como executar o projeto no Windows, mesmo para quem não conhece Docker. Os comandos abaixo são para o **PowerShell**.

**Já instalou tudo e só quer abrir o sistema? Vá para a seção 8.** A instalação completa das seções 2 a 6 é necessária em um computador novo.

## 1. O que é este projeto?

O Observatório Ambiental reúne fotos de cenas e leituras simuladas de temperatura do ar, umidade relativa e pressão atmosférica, seguindo as grandezas do BME280. YOLO detecta objetos e Tesseract reconhece textos; não é necessário haver vaso ou etiqueta.

Você acessa as telas pelo navegador. Por trás delas, programas separados cuidam do login, medições, fotografias e análises. O Docker mantém esses programas funcionando juntos.

Não precisa de sensor físico: um simulador gera as leituras. A análise de imagens é real, mas pode errar. A foto não mede temperatura nem umidade e o sistema não diagnostica doenças da planta.

## 2. O que precisa instalar no computador?

| Programa ou recurso | Precisa? | Para que serve |
|---|---|---|
| Docker Desktop com contêineres Linux e Compose | Sim | Executa os serviços, bancos e processamento. |
| Python 3.12 | Sim, para este passo a passo | Executa os scripts de preparação. A versão usada na validação foi 3.12.10. |
| Navegador | Sim | Abre o site; pode usar Edge, Chrome ou Firefox. |
| PowerShell | Sim, neste guia | É o terminal no qual você digita os comandos. Já acompanha o Windows. |
| Git | Opcional | Necessário se for obter ou atualizar o projeto usando `git clone` e `git pull`. Um ZIP também serve. |
| Microsoft Edge | Só para os testes automatizados de navegador | Os scripts de verificação visual usam o Edge instalado. |
| Editor, como VS Code | Opcional | Facilita ler ou alterar os arquivos. Não é necessário para usar o site. |

Não precisa instalar MongoDB, SeaweedFS, Tesseract, PyTorch ou Nginx diretamente no Windows. O Docker instala essas dependências dentro dos contêineres. Também não precisa de GPU, conta da AWS ou chave de uma API de IA para analisar as fotos.

### Docker Desktop

Use a [página oficial de instalação do Docker Desktop para Windows](https://docs.docker.com/desktop/setup/install/windows-install/), que contém o download e os requisitos atualizados.

Instale e abra o Docker Desktop. Configure o uso de **contêineres Linux**. A virtualização precisa estar habilitada; no caminho com WSL2, siga as orientações do instalador para preparar o WSL. Se for solicitado, reinicie o computador. Espere o Docker concluir a inicialização antes dos próximos passos.

O projeto foi executado em Windows 11, processador Intel de 64 bits e cerca de 8 GB de RAM. Isso descreve a máquina testada, não garante desempenho em qualquer computador com essa memória. Não há mínimo de disco homologado. As imagens Docker, bibliotecas de visão e dados precisam de espaço disponível; a primeira preparação pode ser demorada.

### Python

Instale Python 3.12 de 64 bits. A [página oficial do Python 3.12.10](https://www.python.org/downloads/release/python-31210/) disponibiliza a versão usada na validação; ela não é apresentada aqui como a versão mais recente.

Se usar o instalador tradicional, habilite a opção de adicionar Python ao PATH. Feche e reabra o PowerShell após instalar.

### Internet

Tenha internet durante a primeira instalação: serão baixadas imagens Docker, bibliotecas e pesos do modelo. Depois de preparar tudo, a operação local não depende de uma API de IA externa. Copiar só o código para um computador sem internet não leva junto essas dependências.

## 3. Como obter os arquivos

Você pode receber a pasta do projeto em ZIP e extrair tudo, ou clonar o repositório privado se tiver acesso:

```powershell
git clone https://github.com/rychardssilva/projeto-sistemas-distribuidos.git
cd projeto-sistemas-distribuidos
```

Se usar ZIP, não execute de dentro do arquivo compactado: extraia antes. Confirme que a pasta contém `compose.yaml`, `Dockerfile`, `README.md`, `scripts` e `services`.

Para uma instalação nova, prefira o código do repositório ou um ZIP dele. Não copie `.venv` de outro computador. Não compartilhe `.env`, `.local` ou backups: podem conter senhas e dados privados.

**O código não inclui o banco de dados em funcionamento do computador original.** Ele contém os programas e as imagens de teste versionadas. A transferência dos dados já cadastrados exige backup e restauração; veja a seção 12.

## 4. Abrir o terminal na pasta certa

Abra a pasta do projeto no Explorador de Arquivos, clique na barra de endereço, digite `powershell` e pressione Enter.

Outra opção é abrir o PowerShell e entrar na pasta com `cd`. Exemplo neste computador:

```powershell
cd "C:\Users\rycha\OneDrive\Área de Trabalho\Trabalho de SD"
```

**Em outro PC, substitua esse caminho pela pasta onde você extraiu o projeto.** As aspas permitem usar caminhos com espaços.

Confira se está no lugar certo:

```powershell
Get-Location
Test-Path compose.yaml
```

O segundo comando deve mostrar `True`.

Digite apenas o comando dos exemplos. Não copie o prefixo `PS C:\...>` que aparece no terminal. Não acrescente barras ao final das linhas.

## 5. Conferir as ferramentas

Com o Docker Desktop aberto, execute um comando de cada vez:

```powershell
python --version
docker version
docker compose version
```

O primeiro deve indicar Python 3.12.x. `docker version` deve conseguir mostrar o cliente e o servidor. Se aparecer erro de conexão com o Docker, espere ele iniciar antes de continuar.

Se `python` não funcionar, teste:

```powershell
py -3.12 --version
```

Se esse funcionar, substitua `python` por `py -3.12` nos comandos de preparação deste guia. Caso nenhum funcione, revise a instalação do Python.

## 6. Primeira instalação — execute na ordem

Execute cada etapa e espere terminar. Se algum comando falhar, corrija o erro antes de seguir. Não é necessário ativar `.venv` para estas etapas.

### 6.1. Criar a configuração local

```powershell
python scripts/configure.py
```

Cria `.env`, `.local/s3.json` e `.local/credentials.txt`, com senhas próprias para esta instalação. Se já existe `.env`, o script o preserva. Esse comando não troca senhas de contas que já existem no banco.

### 6.2. Construir os ambientes dos serviços

```powershell
docker compose build
```

Baixa e instala as dependências nos contêineres, incluindo as ferramentas de imagem. É normal esta etapa demorar mais na primeira vez. O tempo depende da internet, disco e recursos do computador.

### 6.3. Iniciar o sistema, ainda sem o processador de imagens

```powershell
docker compose up -d mongodb seaweedfs auth measurements media analysis web nginx
```

O `-d` deixa os programas funcionando em segundo plano. Você pode continuar usando o terminal.

### 6.4. Preparar bancos, contas e dados iniciais

```powershell
python scripts/bootstrap.py
```

Prepara os dois usuários de demonstração, o local estufa-01 e as estruturas necessárias. Aguarde a confirmação dos serviços. O script não apaga os dados existentes.

### 6.5. Preparar o modelo de reconhecimento

```powershell
docker compose run --rm --no-deps analysis-worker python -m scripts.prepare_model
```

Baixa e confere os pesos do YOLO. Eles ficam no volume de modelos. O `--rm` remove apenas o contêiner temporário usado nesse comando; o modelo permanece salvo no volume.

### 6.6. Iniciar o processamento de fotos

```powershell
docker compose up -d analysis-worker
```

O worker executa as análises solicitadas pelo sistema em segundo plano.

### 6.7. Gerar as leituras de demonstração

```powershell
docker compose run --rm simulator
```

Gera 120 leituras, divididas entre o local estufa-01. O horário do cenário começa em **14/11/2026 às 15:00:00, fuso −03:00**. Não são medições capturadas agora por um sensor físico.

O simulador termina depois de enviar os dados. Repetir o mesmo cenário não duplica essas leituras. Ele não precisa ficar aberto durante o uso do site.

### 6.8. Conferir e abrir

```powershell
docker compose ps
Start-Process "http://127.0.0.1:8080"
```

O primeiro comando lista os componentes. Na operação normal são nove serviços ativos; vários mostram `healthy`. Nem todos possuem verificação de saúde configurada, então a ausência dessa palavra, sozinha, não significa erro.

O segundo comando abre o navegador. Você também pode digitar **http://127.0.0.1:8080** diretamente na barra de endereço do navegador.

**Não digite o endereço sozinho no PowerShell.** Ele tentará interpretá-lo como um comando e mostrará “não é reconhecido como nome de cmdlet”. Use `Start-Process`, como acima.

## 7. Login, cadastro e primeiro uso

Para consultar as senhas das contas de demonstração no próprio computador:

```powershell
notepad .local\credentials.txt
```

| Como entrar | Usuário | Permissões |
|---|---|---|
| Botão “Entrar como operador” | `operador` | Consulta, envio de fotos e solicitação de análises. |
| Botão “Acesso de leitura” | `leitor` | Consulta dos dados. |
| Botão “Criar conta” | Você escolhe | Escolha operador ou leitor e entre pelo botão correspondente. |

As senhas das contas de demonstração são geradas na instalação; não existe uma senha universal para todos os computadores.

O cadastro aceita nomes de 3 a 32 caracteres e senhas de 12 a 128 caracteres, com confirmação. Use letras sem acento, números, ponto, hífen ou sublinhado no nome; comece com letra ou número. Nomes são convertidos para minúsculas.

No cadastro você escolhe operador (consulta, envio de fotos e análises) ou leitor (somente consulta). Ambos acessam os dados compartilhados do grupo; não há área privada separada. Há limite de tentativas de login e cadastro; se aparecer a mensagem para aguardar, espere um minuto.

Após entrar, o sistema pode pedir autorização para acessar os dados. Confira as permissões e clique em “Autorizar”. Quando a sessão expirar, entre novamente.

Para conhecer o sistema:

1. Abra as medições e procure as leituras de 14/11/2026 do cenário.
2. Entre como operador para enviar uma fotografia.
3. Informe o local monitorado, horário e origem da imagem.
4. Solicite a análise e consulte o resultado quando terminar.
5. Observe as detecções, o texto reconhecido e a associação com a medição.

Aceita JPEG/PNG de até 10 MiB e 20 megapixels. Para fotos reutilizadas em demonstração, use o horário do cenário e indique a origem correspondente. Para fotos próprias contemporâneas, informe o horário real de captura com fuso. Uma foto de hoje não se associa automaticamente às medições de novembro do cenário.

## 8. Como rodar nas próximas vezes

Depois da instalação completa, você não precisa repetir o download do modelo nem gerar as leituras novamente.

1. Abra o Docker Desktop e espere iniciar.
2. Abra o PowerShell na pasta do projeto.
3. Execute:

```powershell
docker compose up -d
Start-Process "http://127.0.0.1:8080"
```

Espere alguns segundos e atualize a página se os serviços ainda estiverem iniciando. O simulador não inicia automaticamente com esse comando, pois é uma ferramenta de execução separada.

Se todos os contêineres já existem e foram apenas parados, também pode usar `docker compose start`.

Se aparecer `(.venv)` antes de `PS`, significa apenas que um ambiente Python está ativo. Isso não impede os comandos Docker.

## 9. Como parar sem perder os dados

Na pasta do projeto:

```powershell
docker compose stop
```

Você também pode clicar no quadrado de parar do grupo **sd-vasos** no Docker Desktop.

Fechar a janela do terminal não para os serviços iniciados com `-d`.

**Não use `docker compose down -v` para desligar.** A opção `-v` remove volumes e pode apagar bancos, fotos, contas e modelos. Não use a lixeira do Docker como substituto do botão de parar.

## 10. Carregar as fotos de teste automaticamente — opcional

O projeto inclui 12 fotografias autorizadas e 4 versões com etiquetas editadas digitalmente. Copiar esses arquivos não os cadastra automaticamente no sistema novo.

Para enviar e analisar esse conjunto, primeiro prepare as ferramentas locais:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
```

Não é necessário executar `Activate.ps1`: os comandos usam diretamente o Python da pasta `.venv`.

Com o sistema funcionando e o modelo preparado:

```powershell
.venv\Scripts\python -X utf8 -m scripts.evaluate_photos
```

Esse comando cria novas imagens e tarefas no sistema e salva os resultados em `docs/evidencias/photo-evaluation.json`. Cada execução cria uma nova rodada e sobrescreve esse arquivo de relatório. As tarefas anteriores permanecem no banco.

Acertos e erros de reconhecimento são registrados. As montagens são identificadas como modificadas digitalmente e não comprovam desempenho em etiquetas físicas fotografadas.

Para gerar leituras com o horário atual e fotografar durante a execução:

```powershell
docker compose run --rm simulator python -m simulator.run --realtime --site estufa-01 --count 12 --interval 10
```

As leituras continuam simuladas, mas seus horários acompanham o momento da execução.

## 11. Tecnologias usadas por dentro

Esta tabela é para entender o projeto; você não precisa instalar cada item manualmente.

| Tecnologia | Função |
|---|---|
| Python, Flask e Jinja | Código dos serviços e páginas do site. |
| Gunicorn | Executa as aplicações Flask nos contêineres. |
| Authlib e OAuth 2.0 | Autorização e controle de acesso às APIs. |
| SQLite | Persistência de autenticação e sessões. |
| MongoDB e PyMongo | Medições, metadados, tarefas e resultados; PyMongo conecta o código ao banco. |
| SeaweedFS e boto3 | Armazenamento privado das fotos usando uma interface compatível com S3. |
| YOLO11n, Ultralytics, PyTorch e torchvision | Detecção de objetos nas fotos, executada na CPU. |
| Tesseract e pytesseract | Reconhecimento do texto das etiquetas. |
| Pillow | Validação e preparação das imagens. |
| Requests | Comunicação HTTP entre programas. |
| Nginx | Entrada única do site e encaminhamento das requisições. |
| Docker Compose | Organização dos serviços, rede e volumes persistentes. |
| pytest e Playwright | Testes do código e do navegador. |

No Docker Desktop, o grupo principal é **sd-vasos**. Os grupos `sd-restore-*` e `sd-offline-*`, caso existam, são ambientes separados de testes e não precisam ser iniciados. Projetos com outros nomes podem pertencer a outros trabalhos do computador.

## 12. Dados, backup e mudança de computador

Para visualizar os usuários sem comandos SQL, abra `.local/banco/usuarios.html` no navegador. O serviço de autenticação mantém essa página e um espelho SQLite em `.local/banco/auth.sqlite`, atualizados após cadastros e a cada 10 segundos. A pasta aparece após iniciar a versão atual do serviço. Alterar a cópia não muda o sistema; com Docker parado, ela mostra o último estado exportado. Não compartilhe o SQLite, que contém dados de autenticação. Detalhes em [Espelho do banco](docs/ESPELHO_DO_BANCO.md).

As contas, medições e fotos cadastradas ficam em volumes Docker. Não ficam automaticamente no GitHub nem dentro do ZIP do código.

Para criar um backup, após preparar `.venv` como na seção 10:

```powershell
.venv\Scripts\python -X utf8 -m scripts.backup backup
```

Esse comando causa uma pausa temporária nos serviços para copiar os dados de forma consistente e depois os retoma. Os arquivos ficam em `backups/`. O backup inclui configuração privada: proteja-o como protegeria suas senhas.

Para transferir dados existentes, siga a seção de backup e restauração do [guia técnico](docs/DEPENDENCIAS_E_EXECUCAO.md). A restauração usa um projeto novo e volumes novos; não substitua a única cópia dos dados por tentativa e erro.

## 13. Erros comuns e o que fazer

| O que aparece | O que conferir |
|---|---|
| `http://127.0.0.1:8080` não é reconhecido no terminal | Use `Start-Process "http://127.0.0.1:8080"` ou cole o endereço no navegador. |
| `no configuration file provided` | O terminal está fora da pasta do projeto. Entre na pasta que contém `compose.yaml`. |
| `docker` não é reconhecido | Confira a instalação do Docker Desktop e reabra o terminal. |
| Erro ao conectar ao Docker ou ao daemon | Abra o Docker Desktop, espere iniciar e confira `docker version`. |
| `python` não é reconhecido ou abre a loja | Tente `py -3.12`; confira a instalação e o PATH do Python. |
| O site não abre | Confira `docker compose ps`, aguarde os serviços e use exatamente `http://127.0.0.1:8080`. |
| Porta 8080 ocupada | Verifique se outro projeto já usa essa porta. Não pare programas desconhecidos. Alterar a porta do Vasos exige ajustar também `PUBLIC_URL` e o callback OAuth; consulte o guia técnico. |
| Não consegue entrar com uma conta nova | Use “Entrar como operador” para contas cadastradas como operador, ou “Acesso de leitura” para contas de leitor. |
| Senha de demonstração desconhecida | Consulte `.local/credentials.txt`. Rodar `configure.py` novamente não redefine a senha. |
| “Aguarde um minuto” | O limite de tentativas foi atingido; espere antes de tentar novamente. |
| Modelo não encontrado ou worker reiniciando | Confira a etapa 6.5 e os logs do `analysis-worker`. |
| Foto sem medição associada | Confira local, horário e fuso. A busca padrão aceita diferença de até cinco segundos quando não há identificação compartilhada. |
| OCR ilegível ou objeto não detectado | Pode ser uma limitação do reconhecimento, mesmo quando a tarefa termina corretamente. Confira a foto e os resultados. |
| Tela antiga após atualização | Pressione Ctrl + F5. Se o código foi alterado, confirme que as imagens Docker foram reconstruídas e os serviços recriados. |
| Pouco espaço ou preparação muito lenta | Consulte `docker system df`. Não apague volumes de dados para liberar espaço sem backup. |

Para consultar mensagens recentes sem exibir arquivos de senhas:

```powershell
docker compose logs --tail 50 auth web nginx
docker compose logs --tail 100 analysis-worker
```

Para verificar o funcionamento por testes, após preparar `.venv`:

```powershell
.venv\Scripts\python scripts/test_local.py
.venv\Scripts\python -X utf8 -m scripts.smoke
```

Os testes de integração criam registros de teste. Há outras suítes que interrompem serviços propositalmente; não execute testes de falha durante uma apresentação.

## 14. O que este guia não promete

O caminho validado é Windows com Docker Linux em computador de arquitetura x86-64. Instalações em Linux, macOS ou ARM podem precisar de adaptações e não foram homologadas por este guia.

O site está restrito ao próprio computador. `127.0.0.1` no celular aponta para o celular, não para este PC. Acesso pela rede ou publicação na internet exige outra configuração, incluindo revisão de HTTPS e autorização.

A instalação tem um único computador como ponto de falha. Não é uma implantação com alta disponibilidade. O reconhecimento pode errar, e a validação física e a revisão do grupo continuam necessárias para a apresentação.

## 15. Onde encontrar mais informações

- [Guia técnico de execução, configuração e restauração](docs/DEPENDENCIAS_E_EXECUCAO.md)
- [Regras de cadastro e permissões](docs/decisions/002-cadastro.md)
- [Resultados das fotos de teste](docs/AVALIACAO_FOTOGRAFICA.md)
- [Etiquetas para imprimir](docs/ETIQUETAS_PARA_IMPRIMIR.html)
- [Coleta de fotos e ensaio do grupo](docs/COLETA_E_ENSAIO_DO_GRUPO.md)
- [Testes e evidências](docs/TESTES.md)

Antes da apresentação, prepare o ambiente, confirme que consegue entrar, abrir uma foto e consultar uma análise. Faça isso na máquina que será usada para apresentar.
