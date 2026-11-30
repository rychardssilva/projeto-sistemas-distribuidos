# Passo a passo para rodar o Observatório Ambiental

Atualizado em 29 de novembro de 2026.

Este guia é para Windows e PowerShell. Você pode executar os comandos no terminal do VS Code, aberto na pasta do projeto.

## 1. O que precisa estar instalado

- **Docker Desktop**, configurado para contêineres Linux.
- **Python 3.12**, disponível no terminal.
- Um navegador e a pasta completa do projeto.

Na primeira preparação, tenha internet para baixar as imagens e o modelo. Os bancos, o YOLO e o Tesseract rodam dentro do Docker; você não precisa instalá-los diretamente no Windows.

## 2. Abrir o Docker e a pasta do projeto

Abra o Docker Desktop e espere ele terminar de iniciar.

No seu computador, execute no PowerShell:

```powershell
cd "C:\Users\rycha\OneDrive\Área de Trabalho\Trabalho de SD"
```

Em outro computador, substitua esse caminho pela pasta onde o projeto foi colocado. Ela deve conter o arquivo `compose.yaml`.

Confira os programas e a pasta:

```powershell
Test-Path compose.yaml
python --version
docker version
docker compose version
```

O primeiro comando deve mostrar `True`. O Python deve ser 3.12.x, e o Docker deve mostrar informações do cliente e do servidor.

Se `python` não funcionar, mas `py -3.12` funcionar, substitua `python` por `py -3.12` nos comandos executados diretamente no Windows. Não altere os comandos que começam com `docker`.

Se este computador já foi preparado, vá à seção **4. Abrir nas próximas vezes**. A próxima seção é para a primeira instalação ou uma atualização completa do código.

## 3. Primeira instalação ou atualização completa

Execute **um comando por vez**, com o Docker aberto e o terminal na pasta do projeto. Espere cada comando terminar. Se aparecer erro, confira a mensagem antes de continuar.

### 3.1. Preparar configurações e credenciais

```powershell
python scripts/configure.py
```

Cria ou atualiza a configuração local, preservando as credenciais existentes.

### 3.2. Construir os ambientes

```powershell
docker compose build
```

A primeira construção pode demorar porque inclui as dependências de visão e a compilação do Tesseract.

### 3.3. Iniciar bancos, APIs, interface e Nginx

```powershell
docker compose up -d mongodb influxdb seaweedfs auth measurements media analysis web nginx drive-importer sensor-collector
```

O `-d` mantém os serviços em segundo plano. Fechar o terminal não os desliga.

### 3.4. Preparar contas, locais e armazenamento

```powershell
python scripts/bootstrap.py
```

Prepara as contas iniciais, as cinco estufas e o armazenamento das fotos.

### 3.5. Baixar e conferir os pesos do YOLOv8n

```powershell
docker compose run --rm model-prepare
```

Esse é o comando atual para preparar o modelo de detecção.

### 3.6. Iniciar o processamento das fotos

```powershell
docker compose up -d analysis-worker
```

O worker fica em segundo plano, aguardando trabalhos de análise das fotografias.

### 3.7. Gerar as leituras simuladas

```powershell
docker compose run --rm simulator
```

Gera **10 leituras**, distribuídas na semana atual entre Estufa 01 até Estufa 05, com diferentes horários e valores.

### 3.8. Abrir o sistema

```powershell
Start-Process "http://127.0.0.1:8080"
```

Você também pode colar `http://127.0.0.1:8080` diretamente na barra do navegador. Digitar somente o endereço no PowerShell não abre o site.

Depois de atualizar o projeto, entre novamente no site para receber um token válido. Se a tela parecer antiga, pressione **Ctrl + F5**.

## 4. Abrir nas próximas vezes

Abra o Docker Desktop e execute, na pasta do projeto:

```powershell
docker compose up -d
Start-Process "http://127.0.0.1:8080"
```

Não é necessário repetir a construção ou preparar o modelo a cada uso. Os usuários, fotos e medições armazenados continuam disponíveis.

## 5. Mostrar o sistema vazio e depois preencher

### 5.1. Limpar as medições

Encerre qualquer simulador em execução. Depois execute:

```powershell
python scripts/clear_measurements.py
```

Digite **LIMPAR** quando o programa pedir confirmação. Atualize a página no navegador para mostrar a lista vazia.

Esse comando remove somente medições simuladas do nosso InfluxDB. Preserva leituras reais coletadas, usuários, locais, fotos e análises. Não apaga dados da VPS. Fotos de teste podem ficar sem associação após a limpeza.

### 5.2. Preencher novamente com 10 leituras

```powershell
docker compose run --rm simulator
```

Atualize a página para ver os dados. Cada execução acrescenta dez leituras novas e aleatórias; não substitui os registros existentes. Para repetir a demonstração de vazio para preenchido, limpe primeiro.

O cenário pode incluir dias futuros da semana: são dados fictícios para desenvolvimento.

### 5.3. Simular durante a captura de fotos — opcional

```powershell
docker compose run --rm simulator python -m simulator.run --realtime
```

Envia 10 leituras com o horário atual, em intervalos de 10 segundos, para a Estufa 01. Fotografe durante essa execução e selecione o mesmo local ao enviar a foto para testar a associação pelo horário.

## 6. Entrar no sistema e administrar permissões

As contas iniciais são:

| Conta | Finalidade |
|---|---|
| `operador` | Administração do grupo e ações de escrita autorizadas. |
| `leitor` | Consulta dos dados e resultados. |

Consulte as senhas no seu computador:

```powershell
notepad .local\credentials.txt
```

O cadastro público cria somente leitores. Para mudar uma conta já criada, entre como operador, abra **Usuários**, selecione **Operador** ou **Leitor** e clique em **Salvar perfil**. A pessoa deve entrar novamente. Seu próprio perfil precisa ser alterado por outro operador. O comando abaixo continua disponível como alternativa administrativa. Para conceder escrita a outra conta já cadastrada, o grupo pode executar:

```powershell
docker compose exec -T auth flask --app services.auth.app set-role nome.usuario --role operador
```

Substitua `nome.usuario` pelo login correto. Para retirar a escrita, execute:

```powershell
docker compose exec -T auth flask --app services.auth.app set-role nome.usuario --role leitor
```

A pessoa deve entrar novamente depois da mudança. Os tokens JWT têm validade de 15 minutos.

## 7. Consultar dados e enviar fotos

1. Entre no sistema.
2. No menu **Consultas**, escolha uma data ou intervalo e alterne entre as abas **Medições** e **Fotografias e análises**. Os filtros são compartilhados e cada aba tem sua própria paginação.
3. Para enviar uma foto própria, use o **JPEG original da câmera com data EXIF**. O sistema lê a captura automaticamente; uma data digitada não substitui os metadados.
4. Selecione o local correto. A associação atual exige o mesmo local e até dez minutos de diferença entre a captura e a medição.
5. Aguarde o processamento e atualize os resultados da foto.

O horário manual é permitido para cenários de teste sem EXIF. Uma captura de tela ou uma imagem reenviada por aplicativos pode não preservar os metadados da câmera.

O YOLOv8n procura copo, vaso e vaso com planta. O Tesseract 5.5.4 lê os recortes desses objetos. Sem texto confiável, a seção de texto fica oculta.

## 8. Desligar preservando os dados

```powershell
docker compose stop
```

**Não use `docker compose down -v` apenas para desligar:** ele remove os volumes onde os dados ficam armazenados.

## 9. Se algo não funcionar

| Situação | O que conferir |
|---|---|
| Docker não conecta | Abra o Docker Desktop, espere iniciar e confira se usa contêineres Linux. |
| Não encontra o projeto | Entre na pasta que contém `compose.yaml`. |
| O site não abre | Execute `docker compose ps`, aguarde a inicialização e confira a porta 8080. |
| Foto própria recusada | Use o arquivo original com data EXIF. Uma captura de tela pode não ter esses dados. |
| Foto não associa a uma leitura | Confira o local e o horário da captura. A janela atual é de dez minutos. |
| Foto não termina de processar | Confira se `analysis-worker` está em execução e consulte seus logs. |

Para consultar o estado dos serviços:

```powershell
docker compose ps
```

Para consultar mensagens de funcionamento:

```powershell
docker compose logs --tail 50 auth web nginx
docker compose logs --tail 50 analysis-worker
```

## 10. Dados reais do professor

O sistema funciona com simulação sem conectar ao professor. O conector está preparado para **InfluxDB 2**, bucket **horticultura**, mas a conexão real ainda depende do endereço, organização, credencial e identificação dos locais e sensores.

A simulação serve para desenvolvimento e demonstração do funcionamento. Não substitui a validação com os dados reais na avaliação.

## 11. Arquivos úteis

- `LEIA-ME.md`: guia completo de instalação e uso.
- `.local/credentials.txt`: credenciais das contas iniciais.
- `compose.yaml`: definição dos serviços executados pelo Docker.

Não compartilhe `.env`, `.local`, bancos ou backups, pois podem conter credenciais e dados privados.


## Fotos do celular e dashboard

Entre como operador e abra **Fotos do celular** para configurar o Google Drive, conectar a conta, escolher a pasta e definir o local das próximas fotos. Os locais reais podem ser cadastrados nessa página; as cinco estufas são exemplos da simulação. Depois, no celular, basta enviar o JPEG original para a pasta combinada. Não é necessário acessar o site pelo celular.

A preparação inicial no Google Cloud é feita pelo responsável pelo grupo. Siga o [guia do Google Drive](docs/GOOGLE_DRIVE.md). O importador permanece pausado até ser configurado e ativado; ainda é necessário autorizar uma conta Google real.

A **Visão geral** agora tem filtros por local e período, gráficos de temperatura, umidade e pressão, estatísticas, última leitura e fotos com o estado da associação e do processamento. Os alertas permanecem para depois.

## Atualização de 29/11: sensor e OCR

As medições agora ficam no InfluxDB 2 OSS local. O `bootstrap` prepara a instalação atual. Somente ao atualizar uma instalação antiga com leituras no MongoDB, use `python scripts/bootstrap.py --migrate-legacy`; a migração preserva os originais e não é repetida. MongoDB permanece para fotos, resultados e Drive; SQLite e SeaweedFS continuam.

Na apresentação, escolha o transporte com `python -m scripts.configure_sensor`: HTTP, MQTT ou escrita no nosso InfluxDB. Consulte o [guia de conexão](docs/CONEXAO_SENSOR.md). Não é obrigatório existir um banco na VPS; `configure_vps` é somente a alternativa para consultar um InfluxDB remoto. Sem local informado pelo sensor, use **Local da demonstração** nas fotos. Para pausar as entradas, execute `python -m scripts.configure_sensor --pause` e desligue os serviços opcionais conforme o guia. A limpeza de medições apaga somente simulações.

O OCR v6 compara recortes, regiões de placas claras com correção de perspectiva, ampliações alternativas e modos do Tesseract. Seleciona uma tentativa por objeto, remove palavras sobrepostas e descarta fragmentos curtos isolados. Não completa palavras por adivinhação. O processador agenda automaticamente a versão atual para fotos prontas que ainda não a tenham. Resultados anteriores permanecem no histórico; não é preciso clicar em Solicitar análise.
