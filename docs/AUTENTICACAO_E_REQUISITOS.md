# Observatório Ambiental: arquitetura, autenticação e requisitos

Este documento explica o sistema implementado, suas APIs, a comunicação entre os serviços e a correspondência com as anotações do trabalho. A implementação atual acompanha o planejamento da turma; as pendências adiadas estão no relatório técnico.

Para instalar e executar, siga o [LEIA-ME](../LEIA-ME.md). Aqui o foco é entender e apresentar o projeto.

A entrada padrão do site reconhece as permissões reais da conta: ao entrar como leitor, a solicitação OAuth é reduzida para consulta antes da autorização; operadores mantêm as permissões cadastradas. O atalho de leitura continua solicitando somente consulta. Isso não promove contas nem libera escopos adicionais; pedidos explícitos indevidos continuam bloqueados, com uma tela explicativa para a pessoa escolher acesso de leitura ou outra conta.

## 1. Para que serve o projeto?

O Observatório Ambiental reúne medições ambientais e fotografias de um mesmo local, relacionando esses registros pelo horário. Também processa as fotos para detectar objetos com YOLO e extrair textos com Tesseract OCR.

Por exemplo: uma fotografia de uma estufa é registrada às 15h, junto de uma leitura de temperatura, umidade e pressão daquele local. A interface permite consultar a foto, a medição correspondente e o resultado da análise visual. Se houver uma anotação legível na cena, o OCR pode recuperá-la; se houver objetos reconhecidos pelo modelo, o YOLO pode indicar suas classes e posições.

O cenário da avaliação usa fotos de copos, vasos e vasos com planta, com ou sem texto, sem treinamento adicional. A aplicação não faz diagnóstico de plantas nem transforma texto em medição ambiental.

### O sensor de referência

O BME280 mede três grandezas, representadas no projeto assim:

| Grandeza | Campo na API | Unidade |
|---|---|---|
| Temperatura do ar | `temperature_c` | Graus Celsius, °C |
| Umidade relativa do ar | `humidity_pct` | Porcentagem, % |
| Pressão atmosférica absoluta | `pressure_hpa` | Hectopascal, hPa |

As leituras desta entrega são **simuladas**. O cenário semanal gera 10 registros em locais sorteados entre estufa-01 e estufa-05, de segunda a domingo da semana atual do Rio de Janeiro, com temperatura aproximadamente entre 16,5 e 33,5 °C, umidade de 35 a 90% e pressão de 995 a 1025 hPa. Inclui dias futuros como cenário fictício. Os modos de intervalo fixo e tempo real mantêm temperatura de 20 a 30 °C, umidade de 40 a 80% e pressão entre 990 e 1030 hPa. São valores demonstrativos, sem calibração ou integração com sensor físico.

## 2. Checklist do que foi pedido

| Pedido nas anotações | Situação no projeto | Como foi atendido e qual é o limite |
|---|---|---|
| Banco não relacional com série temporal | Implementado | InfluxDB 2 OSS local para leituras reais e simuladas, com instante original e identificação de local/sensor. |
| Dados reais ou simulados do sensor | Simulação e coletor preparados | Ambos gravam no InfluxDB local. A coleta efetiva depende do acesso à VPS fornecido na apresentação. |
| Microsserviço de login e autenticação para acessar os dados | Implementado | O serviço `auth` autentica pessoas e emite tokens OAuth. A API de medições valida esses tokens antes de liberar acesso. |
| Reutilizar a autenticação para o segundo armazenamento | Implementado | A API de fotos usa o mesmo servidor OAuth, com permissões próprias. A API de análises também o reutiliza. |
| Guardar fotos em armazenamento específico, citado como MinIO | Implementado com substituição | Os arquivos ficam no SeaweedFS, acessado pela API S3. O planejamento da turma registra SeaweedFS como a solução definida pelo professor. |
| Comparar medições e fotos pelo instante da captura | Implementado | A associação usa o mesmo local, horário e, quando disponível, um identificador compartilhado de captura. O horário informado não comprova sozinho a simultaneidade real. |
| Processar fotos com Tesseract OCR e YOLO | Implementado | O worker executa ambos e disponibiliza textos, objetos, posições e pontuações para consulta. A qualidade depende da imagem e das classes conhecidas pelo modelo. |
| Nginx como proxy reverso | Implementado | É a entrada HTTP da aplicação e encaminha cada caminho para o serviço correspondente. |
| Microsserviços e autorização OAuth | Implementado | Serviços separados e servidor OAuth 2.0 próprio com Authlib. |
| Docker | Implementado | O Compose organiza aplicações, infraestrutura, rede e volumes persistentes. |
| Código do grupo em Python | Implementado | As aplicações próprias são Python. MongoDB, Nginx, SeaweedFS e outras dependências são programas de terceiros. |
| Identificar materiais externos | Documentado | [Fontes e licenças](FONTES.md), [NOTICE](../NOTICE.md) e o manifesto das imagens registram as referências e os materiais utilizados. |

A fala sobre um e-commerce é uma referência ao trabalho de outro aluno. Não foi tratada como exigência de implementar uma loja no Observatório Ambiental.

## 3. Diagrama da arquitetura

Este é um **diagrama de arquitetura em nível de serviços/componentes**, escrito em **Mermaid**, usando a notação `flowchart TD`. `TD` indica disposição de cima para baixo.

Os retângulos representam partes do sistema. Uma seta indica uma chamada ou dependência na direção apontada. Este desenho mostra a organização geral; não representa a ordem cronológica de um login e não é um diagrama de tabelas de banco de dados nem uma especificação UML formal.

```mermaid
flowchart TD
    Pessoa["Navegador"] --> Nginx["Nginx: entrada HTTP"]
    Nginx --> Web["Web: páginas"]
    Nginx --> Auth["Auth: cadastro, login e OAuth"]
    Nginx --> Medicoes["API de medições"]
    Nginx --> Fotos["API de fotos"]
    Nginx --> Analises["API de análises"]
    Web --> Auth
    Web --> Medicoes
    Web --> Fotos
    Web --> Analises
    Medicoes -->|Valida token| Auth
    Fotos -->|Valida token| Auth
    Analises -->|Valida token| Auth
    Auth --> SQLite["SQLite: autenticação"]
    Web --> Sessoes["SQLite: sessões da interface"]
    Medicoes --> InfluxLocal["InfluxDB 2 local: medições"]
    Medicoes --> Controle["SQLite: catálogo e confirmações de medições"]
    Coletor["Normalização do bucket de entrada"] --> InfluxLocal
    VPS["Sensor → VPS"] -->|JSON HTTP autenticado| Entrada["Entrada do sensor"]
    Entrada --> InfluxLocal
    VPS --> Broker["Broker MQTT"]
    Broker --> Assinante["Assinante MQTT"]
    Assinante --> InfluxLocal
    VPS -->|Escrita restrita| Bucket["Bucket local de entrada"]
    Bucket --> Coletor
    Mongo["MongoDB: fotos, tarefas e análises"]
    Fotos --> Mongo
    Fotos --> S3["SeaweedFS: arquivos das fotos via S3"]
    Analises --> Mongo
    Worker["Worker: YOLO e Tesseract"] --> Mongo
    Worker -->|Obtém foto autorizada| Fotos
    Worker -->|Obtém token de serviço| Auth
    Drive["Importador Google Drive"] -->|Client Credentials| Auth
    Drive -->|Lista e baixa originais| Google["Google Drive externo"]
    Drive -->|Configuração e upload OAuth| Fotos
    Drive -->|Agenda processamento| Analises
    Simulador["Simulador ambiental"] -->|Obtém token de serviço| Auth
    Simulador -->|Envia leituras| Medicoes
    Coletor -->|Consulta Flux somente leitura| Externo["InfluxDB remoto opcional"]
```

### Como ler cada parte

1. **Navegador:** apresenta as páginas e os formulários à pessoa usuária.
2. **Nginx:** recebe o acesso em `http://127.0.0.1:8080` e escolhe o serviço pelo caminho solicitado. A aplicação Web também chama as APIs diretamente pela rede interna do Docker.
3. **Web:** monta as telas, inicia o login OAuth, mantém a sessão e consulta as APIs com o token autorizado.
4. **Auth:** cadastra usuários, verifica senhas, controla os perfis e emite, valida ou revoga tokens.
5. **API de medições:** recebe e consulta as séries temporais e encontra a leitura correspondente a uma captura.
6. **API de fotos:** controla o envio e a recuperação de imagens. Os metadados ficam no MongoDB; os arquivos ficam no SeaweedFS.
7. **API de análises:** registra trabalhos de processamento e permite consultar seus estados e resultados.
8. **Worker:** busca trabalhos pendentes, recupera a foto pela API e executa YOLO e Tesseract fora do pedido HTTP da interface.
9. **Simulador:** usa uma identidade de aplicação para enviar leituras sem exigir login humano em cada envio.

O MongoDB ativo guarda os bancos lógicos `media` e `analysis`; o antigo `measurements` é preservado apenas como origem histórica da migração. Leituras ficam no InfluxDB local. Auth, Web e o controle técnico de medições usam SQLite separados. O controle de medições guarda locais e confirmações, não as séries ambientais.

O GitHub renderiza os blocos Mermaid deste Markdown. Em outro editor, use uma visualização compatível com Mermaid; abrir o arquivo como texto mostra a descrição que gera o desenho.

## 4. Cadastro, autenticação e autorização são coisas diferentes

| Conceito | Pergunta que responde | Aplicação no projeto |
|---|---|---|
| Cadastro | Quem pode ter uma conta? | Cria uma conta de consulta; administração é concedida por outro operador na página Usuários ou pelo comando administrativo. |
| Autenticação | Quem está tentando entrar? | Confere usuário e senha no serviço Auth. |
| Autorização | O que essa identidade pode fazer? | Confere as permissões do token antes de liberar uma operação. |

O OAuth participa da autorização do acesso às APIs. O cadastro de usuário é uma funcionalidade da aplicação, não um fluxo definido pelo OAuth.

### Cadastro e perfis

O cadastro público cria somente leitores. O operador é a administração do grupo e recebe escrita por outro operador na página **Usuários**, ou por comando interno. Nome único, UUID e senha de 12 a 128 caracteres continuam sendo usados.

| Perfil | Permissões OAuth, chamadas de escopos | Uso |
|---|---|---|
| Leitor | `measurements:read`, `media:read`, `analysis:read` | Consultar medições, fotos e resultados. |
| Operador | Todas as permissões de leitura, mais `measurements:write`, `media:write`, `analysis:write` | Também enviar dados/fotos e solicitar processamento. |

A página **Usuários** permite a operadores conceder ou retirar escrita de outras contas. A própria conta não pode alterar seu perfil nessa página. Como alternativa, o grupo pode usar o Docker: `flask --app services.auth.app set-role USUARIO --role operador`. A mudança de perfil revoga tokens existentes. Os dados continuam compartilhados pelo grupo.

As senhas são armazenadas como **hash scrypt**. O sistema compara o hash ao autenticar; não guarda a senha original para exibi-la depois.

### Estamos usando OAuth?

**Sim: OAuth 2.0, com servidor próprio implementado com Authlib.** O projeto usa dois fluxos:

- **Authorization Code com PKCE S256:** para o acesso de pessoas pela interface Web. A Web é um cliente confidencial e também autentica a troca do código com seu segredo.
- **Client Credentials:** para o simulador e o worker agirem como aplicações com permissões limitadas.

Não existe dependência de conta Google ou de outro provedor externo. Também não foi implementado OpenID Connect: o projeto não fornece um fluxo OIDC com `id_token`.

## 5. O caminho completo de um login

1. A pessoa escolhe entrar na interface. A Web cria um valor `state` e um par PKCE, guardando os dados necessários na sessão do servidor.
2. O navegador é redirecionado ao endpoint de autorização do Auth, com cliente, retorno esperado, escopos solicitados e desafio PKCE.
3. O Auth solicita login, verifica o hash da senha e confere se o usuário pode conceder aquelas permissões. O fluxo inclui a autorização apresentada pelo serviço.
4. O Auth redireciona ao retorno cadastrado da Web, `/callback`, com um código temporário. A Web verifica o `state`.
5. A Web troca o código por um token, apresentando suas credenciais e o verificador PKCE. O código é válido por 60 segundos e consumido uma única vez.
6. A Web guarda o token na sessão do servidor. O navegador recebe um cookie de identificação de sessão, sem carregar o token de API nesse cookie.
7. Quando precisa de dados, a Web envia `Authorization: Bearer <token>` à API correspondente. A API consulta o Auth internamente e verifica validade e escopos antes de atender.

O access token é **JWT assinado com HS256**, com validade de 15 minutos. Inclui sub, role, scope, iss, aud, iat, nbf, exp e jti. A introspecção verifica assinatura, algoritmo fixo, emissor, audiência e validade, além do hash e da revogação no SQLite. O conteúdo é legível, não criptografado; não inclui senhas. O token permanece na sessão privada do servidor Web, e o navegador recebe apenas o identificador de sessão. Não há refresh token.

### Diagrama de sequência do acesso

Este segundo desenho é um **diagrama de sequência**, também em Mermaid. Diferentemente do diagrama de arquitetura, ele mostra uma ordem de mensagens, de cima para baixo. É uma representação simplificada do caminho de sucesso; os redirecionamentos da autorização passam pelo navegador.

```mermaid
sequenceDiagram
    actor Pessoa
    participant Navegador
    participant Web
    participant Auth
    participant API as API protegida
    Pessoa->>Navegador: Escolhe entrar
    Navegador->>Web: Inicia login
    Web-->>Navegador: Redireciona com state e desafio PKCE
    Navegador->>Auth: Solicita autorização
    Auth-->>Navegador: Apresenta login e autorização
    Pessoa->>Navegador: Informa credenciais e autoriza
    Navegador->>Auth: Envia formulário
    Auth-->>Navegador: Redireciona com código e state
    Navegador->>Web: Acessa callback
    Web->>Auth: Troca código com credenciais e verificador PKCE
    Auth-->>Web: Token e permissões
    Web->>API: Solicita dados com Bearer token
    API->>Auth: Introspecção autenticada do token
    Auth-->>API: Validade e escopos
    API-->>Web: Dados autorizados
    Web-->>Navegador: Página com os resultados
```

### Validação, erros e saída

A consulta de validade é chamada **introspecção**. Ela ocorre pela rede interna, com credenciais próprias da API solicitante. O Nginx bloqueia a publicação desse endpoint. As APIs não usam cache de introspecção.

- Token ausente ou inválido: `401`, acesso não autenticado.
- Token válido sem a permissão necessária: `403`, operação não permitida.
- Serviço Auth indisponível: `503`, sem liberar acesso por falta de validação.

No logout, a Web revoga o token e limpa sua sessão; o encerramento da sessão central do Auth passa pela confirmação de saída. Há proteção CSRF nos formulários e limitação de tentativas de login/cadastro. Os cookies de sessão usam `HttpOnly` e `SameSite=Lax`.

O ambiente local usa HTTP e uma configuração que permite OAuth nesse ambiente. Uma publicação externa precisa de configuração própria de HTTPS; o Compose atual não é uma implantação pública com TLS.

### Aplicações também possuem identidade

| Cliente OAuth | Função | Permissão |
|---|---|---|
| `web` | Age em nome do usuário que autorizou o acesso. | Escopos concedidos e permitidos ao perfil. |
| `simulator` | Envia leituras simuladas. | Somente `measurements:write`. |
| `drive-importer` | Busca originais no Google Drive e usa as APIs do projeto. | `measurements:read media:read media:write analysis:write`; não escreve medições. |
| `worker` | Recupera imagens e agenda automaticamente as análises pendentes. | `media:read analysis:write`; sem escrita/exclusão de fotos. |
| `measurements`, `media`, `analysis` | Consultam a validade dos tokens recebidos. | Credenciais de introspecção; não são contas de pessoas. |

O worker não precisa salvar o token pessoal do usuário no trabalho de análise. Ele usa sua identidade de serviço para recuperar a imagem após a solicitação de análise ter sido autorizada.

## 6. Quais APIs existem e para que servem?

Uma **API** é uma interface de comunicação entre programas. Um **endpoint** é uma rota dessa interface. `GET` consulta; `POST` envia dados ou solicita uma ação. As APIs do projeto usam HTTP, principalmente com JSON; o envio de foto usa formulário multipart e a recuperação da imagem devolve seus bytes.

### Autenticação e OAuth

| Método e caminho público | Função |
|---|---|
| `GET/POST /auth/register` | Exibir e enviar o cadastro. |
| `GET/POST /auth/login` | Exibir e enviar o login. |
| `GET/POST /auth/oauth/authorize` | Iniciar e confirmar a autorização OAuth. |
| `POST /auth/oauth/token` | Trocar código por token ou obter token de aplicação. |
| `POST /auth/oauth/revoke` | Revogar token. |
| `GET/POST /auth/logout` | Exibir a confirmação e encerrar a sessão do Auth. |

Internamente existe `POST http://auth:8000/oauth/introspect`. Não é uma rota pública para abrir no navegador. O caminho Web `/callback` recebe o retorno OAuth, e a ação Web de logout coordena a revogação e a saída.

### Medições

| Método e caminho público | Função | Escopo |
|---|---|---|
| `GET /api/medicoes/sites` | Listar locais monitorados. | `measurements:read` |
| `POST /api/medicoes/readings` | Registrar uma leitura. | `measurements:write` |
| `GET /api/medicoes/readings` | Consultar leituras com filtros e paginação. | `measurements:read` |
| `GET /api/medicoes/readings/{id}` | Consultar uma leitura pelo identificador. | `measurements:read` |
| `GET /api/medicoes/nearest` | Encontrar a leitura correspondente a um local e horário. | `measurements:read` |

Uma leitura contém `site_id`, `sensor_id`, `captured_at`, `temperature_c`, `humidity_pct`, `pressure_hpa` e `source`, com `capture_id` opcional. O horário precisa informar o fuso. As origens aceitas para leituras nesta versão são `simulated`, `simulated_scenario` e `influxdb`.

O coletor consulta o InfluxDB da VPS e copia as novas leituras para nosso InfluxDB 2 OSS. A API sempre consulta o armazenamento local; simulações também são gravadas nele. Veja [INFLUXDB.md](INFLUXDB.md).

### Fotos

| Método e caminho público | Função | Escopo |
|---|---|---|
| `POST /api/midia/images` | Enviar arquivo, local, instante da captura e origem. | `media:write` |
| `GET /api/midia/images` | Listar fotos e seus estados. | `media:read` |
| `GET /api/midia/images/{id}` | Consultar metadados de uma foto. | `media:read` |
| `GET /api/midia/images/{id}/content` | Recuperar o arquivo com verificação de integridade. | `media:read` |
| `DELETE /api/midia/images/{id}` | Excluir foto e suas análises, com confirmação na interface. | `media:write` e `analysis:write` |

São aceitos JPEG e PNG, até 10 MiB e 20 megapixels. O bucket de imagens é privado. Os envios de leituras e fotos exigem `Idempotency-Key`: repetir uma mesma operação não deve criar outro registro; reutilizar a chave com conteúdo incompatível retorna conflito `409`.

### Análises

| Método e caminho público | Função | Escopo |
|---|---|---|
| `POST /api/analises/jobs` | Solicitar análise de uma foto pelo `image_id`. | `analysis:write` |
| `GET /api/analises/jobs` | Listar trabalhos e histórico. | `analysis:read` |
| `GET /api/analises/jobs/{id}` | Consultar estado e resultado. | `analysis:read` |
| `POST /api/analises/jobs/{id}/retry` | Repetir um trabalho que falhou, dentro do limite. | `analysis:write` |

Os estados são `queued` (na fila), `running` (em processamento), `succeeded` (concluído) e `failed` (falhou). Há controle de posse temporária do trabalho e até três tentativas. O processamento assíncrono permite responder à solicitação sem manter o navegador esperando toda a execução dos modelos.

O contrato detalhado está em [API.md](API.md) e [openapi.json](openapi.json). Esses arquivos descrevem as APIs; os serviços são implementados nos módulos Python de `services/`.

## 7. Como a foto é comparada com a medição?

A correlação combina **local e tempo**. O mesmo horário em locais diferentes não é suficiente para associar registros.

1. O sistema considera o mesmo `site_id`, por exemplo `estufa-01`.
2. Se houver `capture_id` compartilhado dentro da janela de dez minutos, essa correspondência tem prioridade. Fora da janela, não associa.
3. Sem correspondência pelo identificador, procura a medição mais próxima, com diferença de até 600 segundos (dez minutos), incluindo os extremos.
4. Sem registro elegível, informa que não encontrou uma medição correspondente. Não inventa valores.

Por exemplo, para uma foto das 15:00:10, uma leitura das 15:00:08 está dentro da janela padrão. Uma leitura das 15:11:00 está fora dela. As datas são armazenadas em UTC e apresentadas no horário do Rio de Janeiro.

Fotos próprias usam DateTimeOriginal do EXIF, e são recusadas se essa informação estiver ausente. Imagens de desenvolvimento declaradas como cenário podem usar horário manual quando não têm EXIF. O horário de envio não substitui o da captura.

## 8. O que YOLO e Tesseract entregam ao usuário?

**YOLOv8n**, executado com Ultralytics/PyTorch em CPU, detecta objetos pertencentes às classes que o modelo conhece. O resultado inclui nome da classe, pontuação de confiança e caixa delimitadora. Não significa reconhecer qualquer objeto possível ou avaliar a saúde de uma planta.

**Tesseract 5.5.4** executa OCR em português e inglês, priorizando os recortes de cup, vase e potted plant detectados pelo YOLOv8n. Quando não há objeto-alvo ou não há texto legível nesses recortes, tenta a imagem inteira e recortes gerais sobrepostos. Isso permite testar outras cenas, sem ampliar artificialmente as classes detectadas pelo YOLO. Sem texto confiável, o resultado automático continua vazio; operadores podem fazer uma revisão manual identificada.

Os resultados ficam associados à foto e ao trabalho de análise no MongoDB, com versão do processamento e dados de execução. A interface permite consultá-los junto da cena e de suas condições ambientais. Essa consulta é a finalidade implementada: auxiliar a observação e recuperar informações visuais. As anotações do trabalho não definem uma ação automática posterior, como irrigar, disparar diagnóstico ou modificar as medições.

## 9. Docker, Nginx e persistência

O Docker empacota e executa os componentes. Ele não cria por si só o cadastro, o login ou o OAuth: essas funções estão no código do Auth. O Compose configura rede, variáveis, volumes e inicialização dos serviços.

Na execução normal há dez contêineres: `nginx`, `web`, `auth`, `measurements`, `media`, `analysis`, `analysis-worker`, `drive-importer`, `mongodb` e `seaweedfs`. O simulador é executado separadamente quando necessário.

O Nginx é o **proxy reverso**: recebe o pedido do navegador e o encaminha ao serviço adequado. Os prefixos públicos são `/auth/`, `/api/medicoes/`, `/api/midia/` e `/api/analises/`; a raiz atende a Web. Na rede Docker, os serviços se encontram por nomes como `auth:8000`.

Somente a entrada local `127.0.0.1:8080` é publicada pelo Compose. O acesso aos bancos e ao armazenamento ocorre pelos serviços internos.

| Conteúdo | Armazenamento principal | Observação |
|---|---|---|
| Contas, clientes OAuth, códigos e tokens | SQLite do Auth, `/data/auth.sqlite` | Volume persistente do serviço `auth`. |
| Sessões da interface | SQLite da Web | Separado do banco de autenticação. |
| Séries temporais | InfluxDB 2 OSS local | Leituras reais e simuladas, com horário original e tags. |
| Metadados das fotos | MongoDB, banco `media` | Local, datas, hash, chave do objeto e estado. |
| Arquivos das fotos | SeaweedFS, bucket S3 `photos` | O arquivo não fica na coleção de medições. |
| Trabalhos e resultados de OCR/YOLO | MongoDB, banco `analysis` | Estados, tentativas e resultados por versão. |

OAuth protege as operações nas APIs. Separadamente, as APIs usam credenciais técnicas para conectar ao MongoDB e ao S3. O token da pessoa não é uma senha de acesso direto ao banco.

Os volumes mantêm dados quando os contêineres são reiniciados. `docker compose down -v` remove volumes e não deve ser usado apenas para desligar. O nome técnico `sd-vasos` foi preservado para manter a identificação dos volumes de instalações anteriores.

Esta organização é distribuída em processos e serviços, mas a instalação atual roda em um computador. Ela não representa um ambiente de alta disponibilidade com servidores redundantes.

### O banco de usuários e o espelho local

O banco principal de autenticação fica no volume Docker. A cópia `.local/banco/auth.sqlite` e a página `.local/banco/usuarios.html` servem para consulta local. A sincronização é **Docker → pasta local**, feita no início, após alterações de cadastro e por uma verificação periódica de aproximadamente dez segundos. Bloqueios temporários de escrita podem adiar a atualização da cópia.

Alterar a cópia não altera o banco principal. O espelho também não substitui uma estratégia de backup.

A tabela das pessoas chama-se `users`; `id` é sua chave primária UUID, e `username` é único para o login. Sessões, códigos e tokens pessoais referenciam o ID. A coluna `password` contém um hash, e `scope` contém permissões. A tabela `attempts` registra tentativas de autenticação/cadastro e não é a tabela de usuários. As tabelas `clients`, `codes` e `tokens` dão suporte ao OAuth.

A página HTML exibe IDs, nomes e perfis. O SQLite contém dados privados de autenticação, portanto `.local`, `.env`, bancos e backups não devem ser publicados. Veja [como consultar o espelho](ESPELHO_DO_BANCO.md).

## 10. Por que SeaweedFS no lugar do MinIO?

A implementação atual usa **SeaweedFS com API compatível com S3**, acessada pela biblioteca Python `boto3`. S3 é o protocolo/interface de armazenamento de objetos; seu uso aqui não significa hospedar as fotos na nuvem da Amazon. O serviço roda localmente em um contêiner. A compatibilidade S3 é descrita no [repositório oficial do SeaweedFS](https://github.com/seaweedfs/seaweedfs).

Na consulta de 16/11/2026, o [repositório comunitário oficial do MinIO](https://github.com/minio/minio) informa que foi arquivado em 25/04/2026 e está em modo somente leitura. O código continua acessível; isso não significa que todas as formas de usar MinIO desapareceram.

SeaweedFS é outro projeto, não um fork do MinIO. Ele cumpre o papel de armazenamento privado de arquivos por S3 nesta aplicação. O planejamento da turma de 17/11/2026 registra SeaweedFS como definido para o trabalho. As credenciais técnicas de leitura e escrita S3 são distintas.

## 11. O papel das tecnologias

| Tecnologia | Por que está no projeto |
|---|---|
| Python | Linguagem das aplicações próprias, simulador e scripts. |
| Flask | Rotas HTTP, formulários e páginas dos serviços. |
| Gunicorn | Processo servidor que executa as aplicações Flask nos contêineres. |
| Authlib | Implementação dos fluxos de autorização OAuth 2.0. |
| SQLite | Persistência local de autenticação e sessões, sem servidor de banco adicional. |
| MongoDB e PyMongo | Metadados de fotos, trabalhos, resultados e Drive. |
| InfluxDB 2 OSS e Requests | Séries temporais locais e coleta de leitura na VPS. |
| SeaweedFS e S3 | Armazenamento privado dos arquivos de imagem. |
| boto3 | Cliente Python para as operações S3. |
| Ultralytics/YOLOv8n e PyTorch | Detecção de objetos nas fotografias. |
| Tesseract OCR | Reconhecimento dos textos presentes nas imagens. |
| Nginx | Entrada HTTP e encaminhamento aos serviços internos. |
| Docker e Compose | Empacotamento, execução conjunta, rede e volumes. |
| OpenAPI | Descrição estruturada das rotas e dos contratos da API. |
| Mermaid | Diagramas descritos em texto dentro da documentação. |

Não há API paga de inteligência artificial executando a análise das fotos: os modelos e o OCR rodam no worker local. A preparação inicial requer obtenção das dependências e dos pesos do modelo, conforme o guia de instalação. As fontes e licenças externas estão em [FONTES.md](FONTES.md) e [NOTICE.md](../NOTICE.md).

## 12. O que ainda precisa ser confirmado na apresentação?

- **Credenciais do armazenamento:** leitura e escrita do SeaweedFS usam credenciais distintas; as permissões OAuth das APIs também são separadas.
- **Validação no cenário real:** fotografar cenas próprias com anotações e iluminação variadas e conferir a qualidade do OCR/YOLO. Passar nos testes do fluxo não garante acerto visual em toda foto.
- **Horários de captura:** mostrar como as fotos e as leituras foram registradas no mesmo local e instante, distinguindo isso de cenários simulados ou imagens reaproveitadas.
- **Finalidade dos resultados:** apresentar a consulta contextual de imagem, texto, objetos e condições ambientais como a solução implementada, confirmando se o professor espera alguma ação adicional.

Para preparar a demonstração e consultar a verificação técnica existente, use [DEMONSTRACAO.md](DEMONSTRACAO.md) e [TESTES.md](TESTES.md). A [especificação ambiental](MONITORAMENTO_AMBIENTAL.md) detalha unidades e compatibilidade com dados antigos.


## Fotos pelo Google Drive e dashboard

A integração e a configuração pela interface estão descritas em [GOOGLE_DRIVE.md](GOOGLE_DRIVE.md). O leitor pode consultar a dashboard, mas não configurar conexões, cadastrar locais ou importar fotos. O OAuth Google, somente de leitura no Drive, é separado do OAuth/JWT das APIs do projeto. Segredos Google ficam cifrados e não são retornados nas respostas administrativas. Endpoints privados do importador são bloqueados pelo Nginx. A conexão Google real ainda depende do cliente OAuth e do consentimento da conta. Alertas continuam adiados.
