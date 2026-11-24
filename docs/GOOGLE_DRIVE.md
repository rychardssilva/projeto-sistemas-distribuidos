# Fotos do celular pelo Google Drive

O operador configura a entrada no próprio programa, em **Fotos do celular** (`/drive`). No celular, a pessoa fotografa e envia o original para uma única pasta do Google Drive. Ela não precisa renomear arquivos, escrever horários nem criar subpastas de estufas.

```text
Câmera do celular → pasta do Google Drive
                         ↓ busca a cada 30 segundos
                   importador Python
                         ↓ OAuth do projeto
            API de fotos → SeaweedFS + MongoDB
                         ↓
                  análise YOLOv8/OCR
                         ↓
               dashboard e consulta por período
```

O Google Drive funciona como entrada. O arquivo definitivo continua no SeaweedFS. O programa consulta o Drive e não altera, move ou apaga os arquivos da conta Google. Não é necessário abrir o site no celular ou publicar o computador na internet: o importador faz conexões de saída para o Google.

## 1. Preparar uma vez no computador

Com Docker aberto e terminal na pasta do projeto:

```powershell
python scripts/configure.py
docker compose build
docker compose up -d
python scripts/bootstrap.py
```

O novo contêiner `drive-importer` fica ativo, mas não consulta o Google enquanto a conexão não estiver configurada e habilitada. O configure preserva credenciais existentes e acrescenta a identidade interna do importador.

## 2. Criar o acesso no Google Cloud

Essa preparação é feita pelo responsável pelo grupo, uma vez. Não é uma tarefa para cada pessoa que tira fotos.

1. Entre no [Google Cloud Console](https://console.cloud.google.com/) e escolha ou crie o projeto do grupo.
2. Ative a **Google Drive API** nesse projeto.
3. Configure a tela de consentimento OAuth. Se o aplicativo estiver em teste, cadastre a conta Google que será conectada como usuária de teste.
4. Crie um cliente **OAuth 2.0 do tipo Aplicativo da Web**.
5. Cadastre como URI de redirecionamento autorizado o endereço que aparece em **Fotos do celular → Ver o endereço de retorno**. No ambiente padrão:

```text
http://127.0.0.1:8080/drive/callback
```

6. Baixe o JSON desse cliente. Envie-o pelo formulário da etapa 1 na página **Fotos do celular** do programa. Não copie esse arquivo para o repositório nem o publique.
7. Na etapa 2, clique em **Conectar Google Drive**, selecione a conta e autorize a leitura.

O cliente Google é diferente do servidor OAuth do nosso sistema. O login de leitor/operador continua usando nosso Auth. A conexão Google autoriza somente o acesso externo ao Drive.

A permissão solicitada é `drive.readonly`. Ela permite ler arquivos da conta conforme a autorização exibida pelo Google; o código do importador busca apenas imagens diretamente na pasta configurada. O programa não solicita escrita no Drive. Em projetos externos no modo de teste, o Google pode exigir reconexão posterior; acompanhe o estado na página.

Referências oficiais: [OAuth para aplicações Web e acesso offline](https://developers.google.com/identity/protocols/oauth2/web-server) e [escopos da API Drive](https://developers.google.com/workspace/drive/api/guides/api-specific-auth).

## 3. Escolher pasta e local no programa

1. Crie no Google Drive uma pasta para receber as fotos, por exemplo **Fotos do observatório**.
2. Se outra pessoa vai enviar os arquivos, conceda a ela acesso de envio à pasta, sem torná-la pública. A conta conectada ao programa deve conseguir ler os originais.
3. Na etapa 3 do programa, cole o link dessa pasta.
4. Selecione o local das próximas fotos.
5. Marque **Ativar busca automática a cada 30 segundos** e salve o destino.

Os locais Estufa 01 até Estufa 05 são exemplos da simulação. No próprio programa, abra **Cadastrar ou renomear um local monitorado** e informe um identificador estável e um nome. Um exemplo seria identificador `horta-campus` e nome `Horta do campus`; use os nomes reais quando forem conhecidos. Cadastrar um local não cadastra nem modifica um sensor no InfluxDB.

O identificador aceita uma entrada como `Campo 01`, convertida automaticamente para `campo-01`; maiúsculas e acentos também são ajustados. O nome para exibição continua `Campo 01`. Erros de cadastro aparecem na própria seção, mantendo os campos preenchidos. Para renomear, utilize o identificador já salvo e altere somente o nome para exibição.

Os filtros, os envios e a dashboard passam a usar esse catálogo. Para dados reais, o identificador deve corresponder ao `site_map` da configuração InfluxDB. A estrutura dos sensores do professor ainda precisa ser confirmada; a imagem recebida não define sozinha esses identificadores.

Uma pasta de entrada utiliza um local por lote. Se as fotos forem de locais diferentes, o operador deve ajustar o destino no programa antes de cada lote. O sistema não adivinha o local por aparência ou texto da imagem. As fotos já importadas conservam seu local; uma importação em andamento conserva o local reservado inicialmente.

Espere o lote terminar antes de trocar o destino. Na primeira ativação, os JPEG/PNG ainda não processados que já estiverem na pasta também serão considerados. Se o computador estiver desligado, os arquivos aguardam no Drive e serão encontrados quando a entrada automática voltar a funcionar.

## 4. Uso no celular

1. Tire a foto com o aplicativo de câmera.
2. Abra a pasta combinada no Google Drive e use **Fazer upload** para enviar o arquivo original.
3. Aguarde o envio terminar.

Com o computador, o Docker e o importador ligados, a busca seguinte encontra a imagem. O programa salva a foto, agenda a análise e passa a mostrá-la nas consultas. A busca acontece a cada 30 segundos depois de terminar a rodada anterior; tempo de upload, rede e processamento pode aumentar a espera.

Use JPEG original, até 10 MiB e 20 megapixels, com data EXIF. PNG só é aceito nessa entrada se também tiver metadados originais de captura. HEIC ainda não é suportado; em um iPhone, use o modo de câmera **Mais Compatível** para gerar JPEG. Não use captura de tela nem uma cópia recebida pelo WhatsApp.

O horário vem de `DateTimeOriginal` do EXIF. `createdTime`/`modifiedTime` do Drive não substituem o instante da câmera. O upload não remove nem regrava os metadados do original.

## 5. Duplicações, falhas e privacidade

- O identificador do arquivo no Drive fica registrado no MongoDB. Arquivos importados não são importados outra vez ao reiniciar o Docker ou repetir a busca.
- Uma cópia com outro identificador, mas com os mesmos bytes, local e captura, reutiliza a foto existente.
- Uploads usam uma chave de idempotência estável. A criação da análise também é idempotente por foto e versão.
- As reservas de importação têm prazo. Falhas transitórias têm novas tentativas, com espera de dois minutos e limite de três. O operador pode usar **Tentar novamente** depois de corrigir a causa.
- Fotos sem EXIF não recebem uma data inventada. A página mostra o problema e solicita o original.
- Se a foto foi salva mas faltou agendar a análise, a nova tentativa reutiliza a foto. O botão de análise no detalhe também continua disponível.
- Alterar um arquivo já importado no Drive não altera o original guardado no sistema. Excluir uma foto no sistema não a exclui no Drive nem a reimporta automaticamente.
- As configurações e tentativas persistem no MongoDB. Segredos Google e refresh tokens são cifrados com uma chave derivada do segredo privado do serviço de fotos. Não troque esse segredo sem planejar a reconexão das contas.
- Somente operadores configuram a entrada. O importador possui uma identidade OAuth própria. Endpoints que entregam suas credenciais são internos e bloqueados pelo Nginx.
- **Desconectar e pausar** remove a conexão local e interrompe novas importações. As fotos já recebidas continuam disponíveis. Para remover também o consentimento registrado no Google, use a área de conexões da própria conta Google.

Não compartilhe `.env`, arquivos de credenciais, bancos ou backups privados.

## 6. Dashboard

A página **Visão geral** permite filtrar por período e local e mostra:

- Quantidade de leituras e fotos no período.
- Horário da última leitura e tempo desde sua captura.
- Gráficos de temperatura, umidade e pressão, separados por local e sensor.
- Mínima, média e máxima calculadas sobre o período completo.
- Fotos recentes com indicação da associação e do processamento.

O período inicial é a semana atual. O cenário simulado pode conter horários futuros, identificados como tal. A visualização principal **Por leitura** conecta os pontos de cada local em ordem de captura e com espaçamento uniforme; posições iguais de locais diferentes não representam necessariamente o mesmo horário. A opção **Por horário** usa a escala temporal real e deixa sem ligação as lacunas superiores a vinte minutos. Os horários exatos continuam disponíveis no detalhe de cada ponto. Séries muito grandes são reduzidas para exibição, preservando extremos; as estatísticas usam todos os registros consultados, até o limite de 50 mil. Os gráficos rodam no navegador, sem depender de um CDN externo.

Alertas ambientais e notificações continuam adiados. A conexão com uma conta Google real e o ensaio com um celular precisam ser concluídos após o grupo fornecer seu cliente OAuth e autorizar a conta.

Os gráficos possuem aproximação e afastamento, seleção de uma faixa por arraste e restauração do zoom. Os botões da legenda mostram ou ocultam cada série; isso também permite focar os dados de um local. Mouse, toque ou setas do teclado exibem o valor e o instante exatos de uma amostra, com local e sensor. Zoom e legenda afetam somente a visualização, sem modificar as estatísticas do filtro ou os registros armazenados.
