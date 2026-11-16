> Escopo atual: BME280 simulado, pressão em hPa e análise de cenas. Consulte [a especificação atual](MONITORAMENTO_AMBIENTAL.md). Critérios anteriores de etiquetas são históricos.

# Plano geral do projeto de Sistemas Distribuídos

> Atualização de escopo posterior à entrega inicial: o usuário solicitou cadastro pelo site. A implementação e as regras de contas de leitura estão em [decisions/002-cadastro.md](decisions/002-cadastro.md). As restrições de cadastro nas seções originais abaixo são históricas e foram substituídas por essa solicitação.

Monitoramento de vasos com sensores simulados e análise de imagens

Versão 4 em Markdown • 14 de novembro de 2026 • Linguagem do grupo Python

**Estado:** planejamento completo; implementação ainda não iniciada neste documento. Todas as caixas de tarefas começam desmarcadas. Esta versão preserva os requisitos e o GitHub, autoriza a execução contínua das sete sprints e exige um guia de dependências e funcionamento e um relatório final de cumprimento baseado em evidências.

**Arquivo de referência para o Codex:** `PLANO_MESTRE_SISTEMAS_DISTRIBUIDOS.md`.

### Objetivo deste documento

Orientar a construção integral de uma aplicação acadêmica baseada em microsserviços, OAuth 2.0, Docker e Nginx. O plano consolida as informações recebidas, registra as escolhas técnicas e divide a execução em sprints verificáveis para outro agente Codex implementar o projeto.

Decisão de escopo: manter medições temporais, fotos e processamento com YOLO e Tesseract. Usar dados simulados, sem depender do sensor ou da colaboração do Victor. Usar SeaweedFS como armazenamento S3 em substituição ao MinIO. Desenvolver os serviços da aplicação em Python.

### Resultado esperado

O usuário entra no sistema, consulta uma coleta, visualiza temperatura e umidade simuladas, abre a foto correspondente e vê os objetos e textos reconhecidos. O sistema indica se a identificação lida na etiqueta corresponde ao vaso informado e explica como relacionou foto e medição pelo horário.

### Limites e estado atual

Este documento é um plano, não um sistema já implementado ou validado. A última orientação do usuário permite escolher o escopo de sensores e imagens, o fluxo OAuth e o substituto do MinIO; essas escolhas não dependem de nova aprovação do professor para iniciar o desenvolvimento.

Prazo de entrega, tamanho da equipe, máquina de apresentação e formato oficial da avaliação não foram informados. O cronograma usa esforço estimado, não datas prometidas. Por prevenção, o escopo inclui código, documentação, evidências de testes e roteiro de demonstração; a exigência formal desses entregáveis ainda não foi confirmada.

### Como usar com o Codex

Entregar este documento ao Codex dentro da pasta do projeto e solicitar a execução completa das Sprints 0 a 6 em uma única solicitação, sem pausas de aprovação entre sprints. O comando inicial está na seção 12. O apêndice A preserva integralmente as informações e falas trazidas pelo usuário. A implementação deve avançar por critérios de conclusão, registrando decisões, testes e pendências em cada sprint.

## 1 Informações recebidas e decisões

| Informação trazida pelo usuário | Tratamento neste plano |
| --- | --- |
| Banco não relacional com dados temporais reais ou simulados | MongoDB com coleção de séries temporais e simulador Python. |
| Sensor do trabalho com o Victor e desejo de não depender dele | Nenhum sensor físico nem dado externo obrigatório. |
| Login e autenticação reutilizados para os dois armazenamentos | Servidor OAuth central e APIs protegidas para medições e fotos. |
| Fotos tiradas junto das medições e comparação pelo tempo | captured_at em UTC, vase_id e capture_id; correlação temporal explícita. |
| MinIO mencionado especificamente para fotos | SeaweedFS S3 escolhido conforme liberdade posteriormente informada. |
| Tesseract e YOLO para identificar informação na foto | Detectar objeto e ler etiqueta; salvar resultado e exibir conferência. |
| Professor citou Nginx como proxy reverso | Único ponto de entrada público para interface e APIs. |
| Outro aluno relatou microsserviços, OAuth e Docker em e commerce | Relato contextual, não requisito de fazer comércio eletrônico. |
| Cada grupo usa uma linguagem e este grupo usa Python | Todos os serviços próprios em Python; infraestrutura pronta é integrada. |
| Tudo usado da internet deve ser identificado | Registro de fontes, versões, licenças, modelos, imagens e adaptações. |

### Como tratar a ambiguidade original

A fala sobre MinIO indisponível foi relatada por colegas, que pretendiam consultar o professor na terça-feira. A consulta posterior ao repositório oficial mostrou a edição comunitária arquivada e sem manutenção [R1]. O usuário então autorizou escolher a alternativa. Não há necessidade de adotar um fork nem de aguardar essa conversa para executar este plano.

A interpretação inicial de que poderia ser qualquer aplicação com microsserviços, OAuth e Docker fica registrada como interpretação do usuário, não como texto oficial do professor. O tema escolhido cobre também os requisitos mais específicos recebidos.

## 2 Escopo funcional e demonstração

### Fluxo principal

- Cadastrar dois usuários de demonstração e dois vasos por script administrativo local. Não abrir cadastro público na primeira versão.

- Executar o simulador manualmente, gerando temperatura e umidade relativa do ambiente a cada 10 segundos. Não confundir umidade relativa com umidade do solo.

- Carregar uma foto própria com etiqueta VASO 01 ou VASO 02, informando o horário e a origem da imagem.

- Armazenar a medição no MongoDB e o arquivo no SeaweedFS. Os metadados da foto ficam sob responsabilidade do serviço de mídia.

- Processar a foto em segundo plano, persistir OCR e detecções, correlacionar com medições e apresentar os resultados no detalhe da coleta.

### Telas mínimas

| Tela | Conteúdo |
| --- | --- |
| Entrada | Login, saída e indicação de sessão expirada. |
| Painel | Resumo de coletas, fotos pendentes e falhas de análise. |
| Medições | Filtro por vaso e intervalo; tabela paginada; gráfico simples opcional. |
| Fotos | Upload, horário, origem, status e opção de reprocessar. |
| Detalhe | Foto, leitura associada, diferença temporal, OCR, caixas do YOLO e conferência da etiqueta. |

### Cenário acadêmico reproduzível

Dataset inicial: pelo menos 12 fotos próprias, com etiquetas legíveis, pouco legíveis, incorretas e imagens sem vaso; 2 vasos e 120 medições sintéticas. Guardar resultado esperado do OCR e presença de vaso em um manifesto. Não exigir 100% de acerto do modelo: medir e mostrar os erros.

Preparar duas modalidades: carga de um cenário simulado com horários definidos e captura manual com medição simulada no momento da foto. Fotos reutilizadas recebem source=reused_demo e relógio de cenário; nunca são apresentadas como capturas reais daquele instante.

### Fora da primeira entrega

Treinar YOLO, conectar hardware real, diagnosticar doenças de plantas, prever irrigação, usar Kubernetes, publicar na nuvem, enviar notificações ou criar aplicativo móvel. Não adicionar e commerce. Nenhum serviço pago é necessário na arquitetura proposta.

## 3 Arquitetura e tecnologias

| Componente | Escolha e responsabilidade |
| --- | --- |
| web | Python Flask e Jinja2; páginas renderizadas no servidor e agregação de consultas por HTTP. |
| auth | Python Flask e Authlib; usuários, login, consentimento, tokens, revogação e introspecção. |
| measurements | Python Flask e PyMongo; vasos, medições, filtros e correlação temporal. |
| media | Python Flask e boto3; metadados, upload, leitura autorizada e objetos S3 privados. |
| analysis | Python Flask; API de tarefas e resultados. Processo worker da mesma base Python executa YOLO11n e Tesseract. |
| Persistência | MongoDB para medições, mídia, tarefas e resultados. SQLite privado do auth e SQLite privado do web para sessões. |
| Imagens | SeaweedFS comunitário em modo de nó único com API S3; credenciais e volume persistente. |
| Entrada e execução | Nginx, Docker Engine ou Docker Desktop com Compose; processos Linux em contêineres. |

Flask é adotado em todos os serviços para reduzir a variedade de frameworks. Authlib oferece integração documentada para servidor OAuth em Flask [R3]. MongoDB oferece coleções de séries temporais [R4]; SeaweedFS oferece armazenamento S3 [R2]. Versões exatas serão testadas e fixadas na Sprint 0, sem usar latest na entrega.

### Comunicação e isolamento

O navegador acessa somente Nginx. O proxy encaminha / para web, /auth/ para auth e /api/medicoes/, /api/midia/ e /api/analises/ para as APIs. Web consulta as APIs com access token; cada API valida o token no auth. O worker acessa a foto pela API de mídia com credencial própria de serviço.

Uma instância MongoDB basta para a apresentação, com bancos lógicos e usuários distintos por serviço. Cada serviço é dono de seus dados: ninguém lê diretamente as coleções de outro serviço. SQLite de auth e web usa volumes separados e uma única réplica por componente.

A rede interna e a separação de processos demonstram distribuição lógica em uma máquina. Não alegar alta disponibilidade, tolerância à falha do host ou replicação distribuída dos bancos nessa topologia.

## 4 Autenticação e autorização

### Fluxo escolhido

OAuth 2.0 Authorization Code com PKCE S256, usando Authlib. O serviço web atua como cliente confidencial. Login local no auth autentica o usuário; o fluxo OAuth concede acesso às APIs. Não implementar OIDC na primeira versão e não apresentar OAuth, isoladamente, como protocolo de identidade [R3, R5].

- Web cria state, code_verifier e code_challenge e armazena os valores na sessão do servidor; redireciona para /auth/oauth/authorize.

- Auth autentica o usuário, mostra o consentimento para os escopos permitidos e emite código de uso único com validade de 60 segundos.

- Web valida state no retorno e troca o código com o verifier e a autenticação do cliente em /auth/oauth/token. Redirect URI deve coincidir exatamente com a cadastrada.

- Auth emite token opaco aleatório de curta duração, inicialmente 15 minutos. APIs consultam /auth/oauth/introspect com suas próprias credenciais.

- Logout revoga o token, encerra a sessão web e limpa a sessão de login do auth. Sem refresh token no MVP: ao expirar, solicitar nova entrada.

### Permissões

| Perfil ou cliente | Escopos permitidos |
| --- | --- |
| Leitor | measurements:read, media:read, analysis:read |
| Operador | Escopos de leitura mais measurements:write, media:write, analysis:write |
| Simulador | Client Credentials somente para measurements:write |
| Worker de análise | Client Credentials somente para media:read; acesso interno autenticado quando necessário |

Nesta versão, os usuários pertencem a um único grupo e compartilham os dados. Não prometer isolamento entre organizações. O servidor calcula a interseção entre escopos solicitados e permitidos; nunca concede automaticamente tudo que o cliente pedir.

### Regras de segurança e falha

Hash de senha com scrypt ou Argon2; tokens armazenados como hash no auth. No web, tokens ficam no servidor, nunca no cookie de sessão ou localStorage. Cookies HttpOnly e SameSite=Lax; Secure quando HTTPS. Formulários com CSRF, limite de tentativas de login e segredos fora do Git.

Sem token ou token inválido: 401; sem escopo: 403; auth indisponível: 503 e acesso negado. Introspecção sem cache inicialmente. Endpoints internos de introspecção só aceitam clientes de serviço. HTTP permitido apenas no ambiente local isolado, publicado em 127.0.0.1; exposição remota exige HTTPS. Não usar password grant [R5].

## 5 Dados e associação temporal

### Modelos mínimos

| Entidade | Campos essenciais |
| --- | --- |
| Vaso | vase_id, label, created_at. |
| Medição temporal | measurement_id, capture_id, captured_at, received_at, meta {vase_id, sensor_id}, temperature_c, humidity_pct, source. |
| Foto | image_id, capture_id opcional, vase_id, captured_at, uploaded_at, source, object_key, sha256, content_type, size_bytes, status. |
| Tarefa | job_id, image_id, pipeline_version, status, attempts, lease_until, error_code, created_at, updated_at. |
| Resultado | image_id, job_id, OCR bruto e normalizado, detecções, confiança, caixas, versões de ferramentas e pesos, duração, conferência da etiqueta. |
| Identidade | users, oauth_clients, authorization_codes e tokens no banco privado do auth. |

Criar coleção measurements com timeField=captured_at e metaField=meta, sem expiração automática. Usar UTC no armazenamento e ISO 8601 com fuso nas APIs; mostrar America/Sao_Paulo na interface. Não aceitar timestamp sem fuso. Separar horário de captura e horário de recebimento.

### Regra determinística de associação

Primeiro procurar capture_id coincidente e conferir vase_id e diferença temporal. Se não houver identificador compartilhado, escolher a medição mais próxima do mesmo vaso dentro de uma janela inclusiva de 5 segundos. No empate escolher a anterior; empate remanescente por measurement_id. Fora da janela, retornar sem correspondência. Parâmetro configurável e exibido na interface.

Registrar método de associação, delta_ms e identificadores. Mesmo com capture_id, diferença acima da janela gera alerta temporal; não ocultar a divergência. O resultado do OCR apenas confere a etiqueta e nunca altera automaticamente vase_id.

### Idempotência e consistência

Coleções temporais possuem restrições; não pressupor índice único em measurement_id. Usar registro de ingestão em coleção comum com chave única por cliente e chave de idempotência. Serializar o processamento dessa chave; antes de repetir uma inserção após falha, consultar a medição pelo ID. Testar a recuperação do intervalo entre escrita e confirmação.

Medições são imutáveis. Para tarefas usar índice único em image_id e pipeline_version. Metadados e arquivo S3 não compartilham transação: aplicar estados uploading, ready e failed, mais reconciliação de objetos órfãos. Não declarar garantia geral de exactly once.

## 6 Processamento de imagens e APIs

### Pipeline de análise

YOLO11n pré treinado em COCO, executado em CPU, detecta classes como vase e potted plant. Tesseract lê texto com letras grandes e bom contraste. São tarefas diferentes: YOLO não lê a etiqueta e OCR não mede temperatura [R7, R8]. O cenário inicial usa etiquetas do padrão VASO 01.

Executar OCR na imagem inteira com correção simples de contraste e escala; opcionalmente também no recorte detectado. Não impedir OCR quando YOLO não encontrar vaso. Persistir texto original e normalizado, confiança quando disponível e caixas; não tratar pontuação do modelo como probabilidade garantida.

Estados de conferência: corresponde, diverge, ilegível ou ambíguo. A comparação normaliza espaços e maiúsculas e procura o padrão da etiqueta. Nenhuma detecção ou OCR vazio é resultado válido, diferente de falha técnica. A análise não demonstra saúde da planta nem precisão do sensor.

### Execução assíncrona

POST de análise grava tarefa durável no MongoDB e retorna 202. Um worker consulta pendências, obtém lease atômico e processa uma imagem por vez. Renovar lease durante processamento; recuperar lease vencido após interrupção. Até 3 tentativas para falhas transitórias; erro permanente encerra a tarefa com diagnóstico. Sem Redis ou RabbitMQ no MVP.

| Contrato | Comportamento |
| --- | --- |
| POST /api/medicoes/readings | Validar valores e timestamp; Idempotency-Key obrigatório; 201 na criação. |
| GET /api/medicoes/readings | Filtro vase_id, from, to; paginação com limite máximo 100. |
| GET /api/medicoes/nearest | vase_id, captured_at, capture_id opcional e janela; retorna associação ou nenhuma. |
| POST /api/midia/images | Multipart com imagem e metadados; 201 quando objeto e metadados estiverem prontos. |
| GET /api/midia/images/{id}/content | Entrega bytes após autorização; sem bucket público. |
| POST /api/analises/jobs | image_id e versão; 202 ou tarefa existente para chave repetida. |
| GET /api/analises/jobs/{id} | Status, resultado e erro estruturado; sem rastros internos expostos. |

Padronizar erros com code, message e request_id. Validar JPEG/PNG decodificáveis, limite inicial de 10 MiB e 20 megapixels. API de análise verifica a existência e o acesso à imagem antes de aceitar a tarefa. Documentar contratos em OpenAPI, sem precisar trocar Flask por FastAPI.

## 7 Execução local e organização do código

### Ambiente e inicialização

Alvo inicial: Windows 11 com Docker e contêineres Linux. Confirmar recursos na Sprint 0; usar CPU, um worker de inferência e dataset pequeno. Não assumir GPU ou internet durante a apresentação. Baixar imagens Docker, pesos YOLO e dados de idioma Tesseract na preparação e registrar hashes.

Compose inicia nginx, web, auth, measurements, media, analysis, analysis-worker, mongodb e seaweedfs. Simulador e comandos de preparação são serviços executados sob demanda. Só Nginx publica uma porta, vinculada a 127.0.0.1. Bancos e S3 permanecem na rede interna.

Healthchecks de processo e dependências, limites de espera, timeouts HTTP e repetição limitada. Estado de prontidão indisponível não deve matar o processo continuamente. Registrar logs estruturados com request_id, serviço e duração; nunca registrar senhas ou tokens.

### Estrutura proposta

| Diretório ou arquivo | Finalidade |
| --- | --- |
| services/auth e services/web | Servidor OAuth, cliente web e respectivos testes. |
| services/measurements e services/media | APIs de domínio e persistência própria. |
| services/analysis | API, worker e pipeline de visão. |
| simulator e datasets/demo | Simulação, manifesto e fotos autorizadas. |
| infra/nginx e compose.yaml | Proxy, redes, volumes e execução. |
| scripts e tests | Preparação, smoke tests, integração e recuperação. |
| docs | Plano, arquitetura, contratos, decisões, fontes, sprints e demonstração. |
| .env.example e README.md | Configuração sem segredos e comandos de operação. |

### Persistência e recuperação

Volumes separados para MongoDB, objetos SeaweedFS, auth, sessões web e cache de modelos. Parar e iniciar o ambiente deve preservar dados. Criar backup consistente com parada controlada dos escritores, exportação do MongoDB, cópia SQLite e objetos com manifesto; restaurar em volumes novos e validar contagens e hashes.

Não executar docker compose down -v no fluxo normal. Reset destrutivo deve ser comando separado, explicitamente identificado. Instalações necessárias dentro dos contêineres fazem parte da implementação. Se faltar Docker ou virtualização no Windows, explicar o requisito e a intervenção necessária. Criar o repositório privado e enviar código ao GitHub faz parte do plano. Torná-lo público ou disponibilizar a aplicação externamente depende de decisão específica do usuário.

### 7.1 Arquivo obrigatório de dependências e funcionamento

Criar no repositório **`docs/DEPENDENCIAS_E_EXECUCAO.md`**. Esse será o guia principal para instalar, executar, entender e operar o projeto. Começar na Sprint 0, atualizar em todas as sprints e finalizar após validar a instalação na Sprint 6. Não basta listar nomes de ferramentas: documentar a configuração realmente implementada e os comandos realmente testados.

`docs/DEPENDENCIES.md`, se já existir, deve apontar para esse guia, evitando duas listas contraditórias. O README deve oferecer um início rápido e link para o guia completo. O guia é uma entrega da implementação, não uma alegação de que as dependências já foram instaladas nesta versão do plano.

#### Conteúdo obrigatório do guia

1. **Pré-requisitos no computador**
   - Sistema operacional e arquitetura testados, Docker/Compose e Git.
   - No Windows, modo de contêineres Linux e requisitos de virtualização/WSL 2 efetivamente adotados.
   - RAM e espaço livre observados na validação; diferenciar mínimo estimado de configuração testada, sem inventar medições.
   - CPU como modo padrão; GPU opcional e não necessária para cumprir o plano.
   - Conta GitHub necessária para clonar repositório privado e enviar commits; a aplicação local não usa login GitHub.
   - Acesso à internet para preparação inicial e quais recursos podem funcionar offline depois de preparados.
   - Diferenciar o que precisa ser instalado no host do que o Docker instala dentro dos contêineres. Python e Tesseract no host não devem ser exigidos para execução normal via Compose se só forem usados nos contêineres.

2. **Inventário completo de dependências**
   - Tabela com componente/pacote, versão fixada, serviço que utiliza, finalidade, origem oficial, licença e local de instalação.
   - Cobrir dependências Python diretas e arquivos de lock/resolução das transitivas por serviço. Explicar como reproduzir o inventário, sem listar apenas os pacotes mais conhecidos.
   - Cobrir imagens Docker com tag/digest, runtime Python, pacotes do sistema operacional dos contêineres e servidor WSGI.
   - Cobrir pesos YOLO, versão/hash, dados de idioma Tesseract, bibliotecas de processamento de imagem e ferramentas de testes.
   - Separar requisitos de execução, desenvolvimento, testes e recursos opcionais.
   - Documentar mudanças de versão e revalidar compatibilidade antes de atualizar locks.

3. **Configuração e instalação passo a passo**
   - Como clonar o repositório e acessar a pasta no Windows/PowerShell.
   - Como criar configuração local a partir de `.env.example` e gerar segredos sem colocá-los no Git.
   - Tabela de variáveis: nome, finalidade, serviço, valor de exemplo não sensível, obrigatoriedade e valor padrão quando existir.
   - Explicar URLs públicas e internas, porta do Nginx, nomes dos serviços, volumes, bucket e bancos lógicos.
   - Comandos exatos para preparar usuários, clientes OAuth, vasos, bucket, dados de demonstração, modelos e idiomas.
   - Ordem de inicialização e comportamento seguro ao repetir comandos de preparação.
   - Build, inicialização, checagem de saúde e verificação do primeiro acesso.

4. **Como o sistema funciona**
   - Explicar em português o papel de web, auth, measurements, media, analysis, worker, Nginx, MongoDB e SeaweedFS.
   - Explicar o caminho do login/token e o reaproveitamento da autorização nas APIs.
   - Explicar o fluxo da medição simulada, armazenamento da foto, tarefa de análise, OCR, YOLO e resultado exibido.
   - Explicar propriedade dos dados, comunicação HTTP, correlação temporal, estados de processamento e falhas parciais.
   - Explicar onde ficam dados, fotos, resultados, credenciais e logs, sem revelar segredos.

5. **Como usar no dia a dia**
   - Iniciar e parar sem apagar dados; descobrir endereço de acesso e obter credenciais locais de demonstração de forma segura.
   - Fazer login, gerar simulação, enviar foto, acompanhar análise e consultar a comparação.
   - Rodar testes, consultar logs, verificar status e reprocessar falha conforme o comportamento implementado.
   - Reiniciar, fazer backup, restaurar e atualizar o ambiente; deixar reset destrutivo isolado e claramente identificado.
   - Diferenciar ambiente de demonstração e dados reais; informar limites e permissões de cada perfil.

6. **Solução de problemas**
   - Docker indisponível, virtualização desativada, falta de memória/espaço, porta ocupada e autenticação GitHub ausente.
   - Erros de callback OAuth, token expirado, 401, 403 e auth indisponível.
   - S3/banco indisponíveis, bucket ausente, upload rejeitado e foto sem medição correspondente.
   - Tesseract ou idioma ausente, pesos YOLO não preparados, OCR vazio e tarefa parada no worker.
   - Para cada problema: sintoma, diagnóstico, comando de verificação e solução comprovada ou hipótese explicitamente indicada.

#### Componentes que devem aparecer no inventário

| Grupo | Componentes previstos a confirmar e fixar durante a implementação |
| --- | --- |
| Host e versionamento | Git, Docker, Compose e ferramenta de acesso ao GitHub; WSL 2 quando adotado no Windows |
| Runtime e APIs | Python, Flask, Jinja2, servidor WSGI e bibliotecas HTTP efetivamente utilizadas |
| Autorização e sessões | Authlib, implementação de hash de senhas, persistência SQLite e bibliotecas de sessão/CSRF adotadas |
| Medições e tarefas | MongoDB e PyMongo |
| Mídia | SeaweedFS comunitário, boto3 e respectivas dependências resolvidas |
| Visão e OCR | Ultralytics, PyTorch e demais dependências resolvidas do modelo, YOLO11n, Tesseract, dados de idioma, pytesseract, Pillow e outros pacotes de imagem realmente utilizados |
| Infraestrutura | Nginx, imagens base e pacotes de sistema necessários dentro de cada contêiner |
| Qualidade | pytest e ferramentas efetivamente utilizadas para testes de API, integração e interface |

A tabela é o ponto de partida do inventário, não uma lista de versões homologadas. Não instalar componentes redundantes apenas para preencher a tabela; registrar exatamente o que o projeto usa. Bibliotecas adicionais adotadas também devem entrar no guia e nas referências.

**Critério de aceitação:** outra pessoa consegue seguir o guia em ambiente limpo, iniciar o sistema e reproduzir o cenário principal. Registrar esse ensaio e seus limites no relatório final.

## 8 Plano detalhado das sprints

### 8.1 Ordem e forma de execução

As sete sprints são numeradas de **0 a 6**. Cada uma contém pré-requisitos, etapas, entregáveis e critérios de conclusão. O objetivo não é apenas criar pastas ou funções vazias: cada sprint precisa demonstrar o comportamento descrito com evidência.

| Sprint | Resultado principal | Dependência | Esforço inicial estimado |
| --- | --- | --- | --- |
| 0 | GitHub, ambiente e provas de viabilidade | Pasta do projeto e acesso ao ambiente | 1 a 2 dias |
| 1 | OAuth real e APIs protegidas atrás do Nginx | Sprint 0 | 2 a 3 dias |
| 2 | Simulador e medições temporais persistidas | Sprint 1 | 1 a 2 dias |
| 3 | Fotos privadas e associação temporal | Sprint 2 | 1 a 2 dias |
| 4 | Processamento real com YOLO e Tesseract | Sprint 3 | 2 a 3 dias |
| 5 | Interface e fluxo completo do usuário | Sprint 4 | 1 a 2 dias |
| 6 | Recuperação de falhas e entrega acadêmica | Sprint 5 | 1 a 2 dias |

Total de referência: **9 a 16 dias de esforço**, não prazo garantido. Revisar após a Sprint 0, considerando equipe, prazo real e máquina. Não há data de entrega informada.

### 8.2 Sprint 0 — Preparação e provas de viabilidade

**Objetivo:** confirmar que as escolhas técnicas funcionam no ambiente antes de construir as funcionalidades completas.

**Pré-requisitos:** pasta escolhida para o projeto. Não depender de sensor físico ou material do Victor.

#### Etapa 0.1 — Inspecionar e registrar o ambiente

- [ ] Ler este plano inteiro e as instruções locais, incluindo `AGENTS.md`, se existir.
- [ ] Inspecionar os arquivos atuais e preservar qualquer trabalho já existente.
- [ ] Verificar Git, Docker, Compose e acesso ao daemon Docker.
- [ ] Registrar sistema operacional, arquitetura, RAM, espaço livre e CPU disponíveis.
- [ ] Adotar CPU como referência; GPU não é requisito.
- [ ] Verificar acesso às fontes oficiais para baixar dependências e modelos.
- [ ] Registrar em `docs/AMBIENTE.md` o que está disponível e os bloqueios reais.
- [ ] Se Docker não funcionar, implementar o que independe dele e deixar a integração pendente; não declarar a sprint concluída.

#### Etapa 0.2 — Criar a estrutura inicial

- [ ] Criar `services/auth`, `services/web`, `services/measurements`, `services/media` e `services/analysis`.
- [ ] Criar `simulator`, `infra/nginx`, `scripts`, `tests`, `datasets/demo` e `docs`.
- [ ] Copiar este plano para `docs/PLANO_MESTRE.md` sem perder o relato original.
- [ ] Criar `docs/STATUS.md`, `docs/FONTES.md`, `docs/DEPENDENCIAS_E_EXECUCAO.md` e `docs/decisions/`.
- [ ] Criar `.gitignore`, `.env.example` sem segredos e `README.md` inicial.
- [ ] Separar dependências por serviço para não instalar PyTorch em todos os contêineres.
- [ ] Criar inventário de dependências, versões, requisitos do host e comandos iniciais em `docs/DEPENDENCIAS_E_EXECUCAO.md`, conforme a seção 7.1.
- [ ] Escolher e registrar uma versão testada de Python, inicialmente avaliar Python 3.11.

#### Etapa 0.2.1 — Criar e configurar o repositório no GitHub

**Objetivo:** versionar código, documentação e histórico desde o início. Nome sugerido: `projeto-sistemas-distribuidos`. Visibilidade inicial: **privado**.

- [ ] Verificar se existe repositório local ou remoto escolhido; reutilizar o correto e preservar seu histórico.
- [ ] Verificar a conta GitHub autenticada e o proprietário do repositório; esclarecer o destino se houver dúvida entre contas ou organizações.
- [ ] Se faltar autenticação, orientar o login pela ferramenta disponível, sem pedir senha ou token no chat. Continuar tarefas locais independentes e registrar o envio como pendente.
- [ ] Inicializar Git somente se necessário e configurar identidade de commits com dados reais fornecidos ou já configurados.
- [ ] Usar `main` como branch principal em repositório novo, sem renomear branches existentes automaticamente.
- [ ] Criar o repositório privado pela integração disponível, GitHub CLI ou interface oficial.
- [ ] Evitar histórico remoto separado com README automático quando já houver commits locais.
- [ ] Configurar `origin` e conferir sua URL; não sobrescrever remotos existentes silenciosamente.
- [ ] Revisar `.gitignore` antes do primeiro commit: excluir `.env`, senhas, tokens, bancos locais, volumes Docker, backups, ambientes virtuais, caches, logs e pesos dos modelos.
- [ ] Versionar `.env.example` apenas com exemplos sem segredos.
- [ ] Incluir README, plano mestre, fontes, código, testes, Dockerfiles e configuração do Compose/Nginx.
- [ ] Para modelos grandes, guardar instruções de download, versão e hash em vez dos pesos no Git.
- [ ] Incluir fotos de demonstração somente quando pequenas, autorizadas e sem dados privados; manter manifesto de origem.
- [ ] Revisar arquivos preparados e diferenças para evitar segredos ou arquivos grandes desnecessários.
- [ ] Fazer primeiro commit com mensagem clara e enviá-lo ao GitHub privado.
- [ ] Configurar acompanhamento da branch remota e conferir que o commit aparece no repositório correto.
- [ ] Confirmar que o repositório permanece privado.
- [ ] Registrar URL, proprietário, branch principal e hash do commit inicial no README e em `docs/STATUS.md`.

**Entregáveis:** repositório privado, remoto configurado, primeiro commit enviado e instruções de clonagem.

**Critério de conclusão:** primeiro commit disponível no remoto correto, sem segredos versionados. Se houver bloqueio de autenticação, registrar a etapa como pendente e continuar tarefas locais independentes; não afirmar que o GitHub foi configurado.

#### Etapa 0.3 — Validar a infraestrutura mínima

- [ ] Criar Compose com MongoDB, SeaweedFS comunitário e volumes persistentes.
- [ ] Configurar usuários e credenciais locais sem inseri-los no Git.
- [ ] Testar a API S3 com boto3 usando endpoint configurável e bucket privado.
- [ ] Fazer upload, download e comparação SHA-256 de um arquivo de ensaio.
- [ ] Confirmar que acesso sem credenciais não permite ler o objeto.
- [ ] Criar uma coleção temporal de ensaio no MongoDB e gravar uma medição com UTC.
- [ ] Reiniciar os contêineres e conferir persistência do arquivo e da medição.
- [ ] Fixar tags ou digests das imagens efetivamente testadas; não entregar `latest`.

#### Etapa 0.4 — Provar OAuth em Python

- [ ] Criar uma prova pequena com Flask e Authlib, separando servidor e cliente OAuth.
- [ ] Cadastrar cliente confidencial e uma redirect URI exata.
- [ ] Executar Authorization Code com PKCE S256.
- [ ] Confirmar troca válida de código por token.
- [ ] Confirmar rejeição de `code_verifier` errado.
- [ ] Registrar as APIs da biblioteca utilizadas e a versão testada.
- [ ] Manter o código da prova reaproveitável na Sprint 1, sem chamá-lo de implementação completa.

#### Etapa 0.5 — Provar o processamento em CPU

- [ ] Preparar uma foto de ensaio com origem e permissão registradas.
- [ ] Instalar o mecanismo Tesseract no contêiner; `pytesseract` sozinho não contém o mecanismo OCR.
- [ ] Preparar dados de idioma necessários e registrar versões.
- [ ] Baixar o modelo YOLO11n de fonte oficial e registrar URL, versão e hash.
- [ ] Rodar detecção real em CPU e salvar saída de ensaio.
- [ ] Rodar OCR real e salvar o texto reconhecido.
- [ ] Medir duração e identificar consumo de memória aproximado.
- [ ] Se uma imagem sintética for usada para OCR, não usá-la como prova de desempenho do YOLO em fotografias.

#### Etapa 0.6 — Fechar a sprint

- [ ] Documentar arquitetura inicial, versões e comandos reproduzíveis.
- [ ] Registrar decisões sobre fluxo OAuth, SeaweedFS e execução sem GPU.
- [ ] Atualizar fontes e o status das três provas: S3, OAuth e inferência.
- [ ] Informar bloqueios e limitações com evidências.

**Entregáveis:** repositório privado com primeiro envio, estrutura inicial, Compose de desenvolvimento, provas executáveis, registros de ambiente/dependências/fontes e relatório da sprint.

**Critério de conclusão:** as três provas executam de verdade; MongoDB e S3 preservam dados; PKCE inválido é rejeitado; OCR e YOLO rodam em CPU. Uma prova não executada ou a etapa do GitHub pendente impede marcar a Sprint 0 inteira como concluída, sem impedir tarefas locais independentes.

### 8.3 Sprint 1 — Autenticação, autorização e proxy reverso

**Objetivo:** disponibilizar login central e controle de acesso reutilizável nos serviços.

**Pré-requisito:** Sprint 0 concluída ou limitação explicitamente registrada que não afete a funcionalidade em desenvolvimento.

#### Etapa 1.1 — Persistir identidades e clientes

- [ ] Criar banco SQLite exclusivo do auth em volume persistente.
- [ ] Modelar usuários, clientes OAuth, códigos de autorização e tokens.
- [ ] Armazenar senhas com hash adequado e tokens por hash.
- [ ] Criar comandos administrativos locais para preparar usuário leitor e operador.
- [ ] Gerar credenciais de demonstração localmente; documentar como obtê-las sem expor segredos em logs.
- [ ] Cadastrar cliente web, simulador e clientes de introspecção das APIs.
- [ ] Cadastrar cliente de serviço do worker para leitura de mídia.
- [ ] Definir os escopos permitidos para cada usuário e cliente.

#### Etapa 1.2 — Implementar o servidor OAuth

- [ ] Implementar tela e submissão de login com sessão do auth.
- [ ] Implementar autorização e consentimento para o cliente web.
- [ ] Configurar Authorization Code com PKCE S256 obrigatório.
- [ ] Emitir código de uso único com validade de 60 segundos.
- [ ] Implementar token opaco com validade inicial de 15 minutos.
- [ ] Implementar Client Credentials para clientes de máquina autorizados.
- [ ] Implementar introspecção autenticada e revogação.
- [ ] Nunca emitir escopos além dos autorizados ao usuário e ao cliente.
- [ ] Não implementar password grant; não inventar um protocolo próprio.

#### Etapa 1.3 — Implementar o cliente web

- [ ] Criar entrada, callback e logout no serviço web.
- [ ] Guardar `state`, `code_verifier` e token na sessão do servidor.
- [ ] Usar cookie somente como identificador de sessão; não colocar token no cookie.
- [ ] Validar `state` e usar redirect URI exata no callback.
- [ ] Renovar identificador de sessão após login para evitar fixação de sessão.
- [ ] Expirar a sessão de acesso quando o token vencer e orientar novo login.
- [ ] No logout, revogar token e encerrar sessões do web e do auth por fluxo explícito protegido contra CSRF.
- [ ] Diferenciar nomes/caminhos dos cookies de auth e web para evitar colisões no mesmo domínio.

#### Etapa 1.4 — Proteger APIs e configurar Nginx

- [ ] Criar endpoint de prova protegido em cada API de domínio.
- [ ] Validar access token por introspecção em cada requisição protegida, sem cache inicialmente.
- [ ] Verificar escopo específico em cada operação.
- [ ] Validar destinatário ou lista de recursos permitidos do token, impedindo uso fora das APIs autorizadas.
- [ ] Retornar 401 para token ausente/inválido, 403 para escopo insuficiente e 503 se o auth estiver indisponível.
- [ ] Configurar Nginx como entrada única e documentar remoção/preservação dos prefixos das rotas.
- [ ] Diferenciar URLs públicas de autorização/callback e URLs internas de token/introspecção entre contêineres.
- [ ] Permitir apenas os cabeçalhos encaminhados pelo proxy confiável.
- [ ] Bloquear no Nginx exposição pública dos endpoints de introspecção e administração interna.
- [ ] Implementar CSRF, limites de tentativas e cookies HttpOnly/SameSite; usar Secure quando houver HTTPS.

#### Etapa 1.5 — Validar e documentar

- [ ] Testar login válido e senha incorreta.
- [ ] Testar `state` inválido, código reutilizado, código expirado e PKCE incorreto.
- [ ] Testar redirect URI não cadastrada.
- [ ] Testar expiração e revogação do token.
- [ ] Testar leitor tentando escrever e simulador tentando ler mídia.
- [ ] Parar auth e confirmar que APIs negam acesso sem falhar abertas.
- [ ] Verificar que cookies, páginas e logs não expõem tokens ou senhas.
- [ ] Atualizar contratos, fontes e instruções de execução.

**Entregáveis:** auth persistente, cliente web funcional, Nginx, proteção das APIs e testes de integração OAuth.

**Critério de conclusão:** login real funciona pelo Nginx, os serviços aplicam escopos e os testes de acesso indevido falham conforme esperado. Mock não comprova o fluxo OAuth integrado.

### 8.4 Sprint 2 — Vasos, simulador e séries temporais

**Objetivo:** produzir e consultar medições temporais sem hardware físico.

#### Etapa 2.1 — Preparar o domínio de medições

- [ ] Criar banco lógico e usuário MongoDB exclusivos do serviço measurements.
- [ ] Criar coleção de vasos e comando idempotente para cadastrar VASO 01 e VASO 02.
- [ ] Criar coleção temporal com `timeField=captured_at` e `metaField=meta`.
- [ ] Criar índices permitidos para consultas por vaso e tempo.
- [ ] Criar coleção comum de controle de ingestão com chave única por cliente e Idempotency-Key.
- [ ] Definir medições imutáveis e política de repetição antes de implementar a ingestão.

#### Etapa 2.2 — Implementar escrita e consulta

- [ ] Implementar POST de leituras com validação de vaso, sensor, unidades e origem.
- [ ] Aceitar `captured_at` com fuso e normalizar para UTC.
- [ ] Registrar `received_at` no servidor separadamente.
- [ ] Validar umidade relativa entre 0 e 100 e temperatura como número finito; documentar limites de ensaio.
- [ ] Rejeitar NaN, infinito, campos incompatíveis e timestamps sem fuso.
- [ ] Exigir Idempotency-Key para escrita e retornar o mesmo resultado em repetição do mesmo payload.
- [ ] Retornar 409 se a mesma chave vier com conteúdo diferente.
- [ ] Serializar ingestões da mesma chave e recuperar escrita interrompida sem duplicação visível.
- [ ] Implementar listagem por vaso e intervalo, ordenação determinística e paginação até 100 itens.
- [ ] Implementar consulta por measurement_id e listagem dos vasos.

#### Etapa 2.3 — Criar simulador Python

- [ ] Autenticar o simulador por Client Credentials.
- [ ] Gerar temperatura e umidade relativa do ambiente, explicitamente sintéticas.
- [ ] Permitir seed, quantidade de leituras, intervalo, vaso e instante inicial configuráveis.
- [ ] Gerar capture_id e measurement_id estáveis para repetição do cenário.
- [ ] Criar modo em tempo real, inicialmente a cada 10 segundos.
- [ ] Criar modo de carga rápida de cenário para não esperar durante a demonstração.
- [ ] Gerar cenário com 120 medições totais, distribuídas entre dois vasos.
- [ ] Implementar timeout e repetição limitada reutilizando a mesma chave de idempotência.
- [ ] Permitir interromper o simulador sem interromper os demais serviços.

#### Etapa 2.4 — Testar a persistência e a ingestão

- [ ] Verificar contagens, intervalos e separação entre vasos.
- [ ] Reenviar payload e confirmar ausência de duplicata.
- [ ] Enviar a mesma chave simultaneamente e verificar uma única leitura visível.
- [ ] Simular interrupção entre inserção temporal e confirmação do controle de ingestão.
- [ ] Testar filtro de tempo e conversão UTC/horário de São Paulo.
- [ ] Reiniciar serviço e banco e conferir persistência.
- [ ] Confirmar que leitor consulta e não escreve.
- [ ] Documentar limitações de idempotência e não alegar exactly once universal.

**Entregáveis:** API de vasos/leituras, simulador, cenário reproduzível e testes de ingestão.

**Critério de conclusão:** as 120 medições podem ser geradas e consultadas, repetidas sem duplicação visível e preservadas após reinício.

### 8.5 Sprint 3 — Fotos privadas e associação temporal

**Objetivo:** guardar fotografias e relacioná-las corretamente às leituras do mesmo vaso.

#### Etapa 3.1 — Implementar armazenamento de mídia

- [ ] Criar banco lógico e usuário MongoDB exclusivos do serviço media.
- [ ] Criar bucket privado no SeaweedFS por comando idempotente.
- [ ] Configurar boto3 por variáveis de ambiente; não acoplar código a URL fixa.
- [ ] Criar identificador de foto e chave S3 gerada pelo servidor.
- [ ] Registrar metadados, tamanho e SHA-256.
- [ ] Implementar estados uploading, ready e failed.
- [ ] Nunca apresentar foto como pronta antes de confirmar arquivo e metadados.

#### Etapa 3.2 — Implementar upload e recuperação

- [ ] Receber JPEG/PNG por multipart, com vaso, horário, origem e capture_id opcional.
- [ ] Validar o conteúdo real da imagem, não apenas extensão ou Content-Type.
- [ ] Limitar a 10 MiB e 20 megapixels inicialmente; aplicar também limite coerente no Nginx.
- [ ] Desconsiderar nome de arquivo enviado pelo usuário para formar caminhos internos.
- [ ] Rejeitar timestamp sem fuso e registrar uploaded_at separadamente.
- [ ] Preservar informação de orientação necessária para análise e apresentação.
- [ ] Implementar lista paginada, detalhe dos metadados e download autenticado.
- [ ] Retornar 404 para imagem inexistente e 409 quando a operação exigir imagem pronta e ela ainda não estiver pronta.
- [ ] Não expor URL pública permanente nem credenciais S3 no navegador.
- [ ] Prever repetição de upload com chave idempotente, sem criar objetos extras inadvertidamente.

#### Etapa 3.3 — Implementar correlação temporal

- [ ] Adicionar endpoint nearest no serviço de medições.
- [ ] Priorizar capture_id compartilhado, verificando vaso e horário.
- [ ] Sem capture_id correspondente, procurar a medição mais próxima do mesmo vaso.
- [ ] Usar janela inclusiva inicial de 5 segundos e retorno explícito quando não houver correspondência.
- [ ] Resolver empate pela medição anterior; depois por measurement_id.
- [ ] Retornar método, delta_ms, janela aplicada e identificadores envolvidos.
- [ ] Se capture_id coincidir mas horário divergir além da janela, retornar vínculo com alerta temporal, sem marcar como coincidência temporal válida.
- [ ] Correlacionar no servidor por APIs; não fazer leitura direta do banco de outro serviço.

#### Etapa 3.4 — Recuperar falhas parciais

- [ ] Simular falha do S3 antes do upload e registrar erro sem metadado ready.
- [ ] Simular arquivo gravado com falha posterior na confirmação do metadado.
- [ ] Criar comando de reconciliação com modo de diagnóstico antes de qualquer remoção.
- [ ] Reconciliar uploads incompletos e listar objetos órfãos.
- [ ] Manter prazo de retenção antes de limpar órfãos para evitar apagar operação ainda em andamento.
- [ ] Documentar ausência de transação distribuída entre MongoDB e S3.

#### Etapa 3.5 — Validar os casos de associação

- [ ] Foto e medição com mesmo horário.
- [ ] Foto entre duas medições, com escolha da mais próxima.
- [ ] Empate, limite exato de 5 segundos e caso fora da janela.
- [ ] Medição próxima de outro vaso que não pode ser escolhida.
- [ ] Falta de qualquer medição compatível.
- [ ] capture_id correto com horário incompatível.
- [ ] Upload inválido, grande demais e acesso sem autorização.
- [ ] Reinício preservando metadados e bytes da foto.

**Entregáveis:** armazenamento S3 privado integrado, API de mídia, correlação temporal e reconciliação.

**Critério de conclusão:** a foto só abre com permissão, persiste e recebe associação temporal explicável sem misturar vasos ou esconder divergências.

### 8.6 Sprint 4 — OCR e detecção de objetos

**Objetivo:** executar análise real em segundo plano e guardar os resultados úteis para o usuário.

#### Etapa 4.1 — Preparar dados de avaliação

- [ ] Reunir pelo menos 12 fotos próprias ou autorizadas com origem registrada.
- [ ] Incluir etiquetas legíveis, texto difícil, etiqueta divergente, imagem sem vaso e, quando possível, múltiplas etiquetas.
- [ ] Criar manifesto com nome, origem, permissão, vaso esperado, texto esperado, presença de vaso e horário de cenário.
- [ ] Distinguir dados de teste sintéticos de fotos reais.
- [ ] Usar recursos autorizados como ensaio se faltarem fotos próprias; deixar a substituição/validação final registrada.
- [ ] Não solicitar nada ao Victor como dependência.

#### Etapa 4.2 — Criar tarefas duráveis

- [ ] Criar banco lógico e usuário exclusivos de analysis.
- [ ] Implementar POST de tarefa, consulta de status e consulta de resultado.
- [ ] Validar que a imagem existe, está pronta e pode ser lida pelo solicitante.
- [ ] Gravar tarefa antes de retornar 202.
- [ ] Deduplicar por image_id e pipeline_version.
- [ ] Definir estados queued, running, succeeded e failed.
- [ ] Criar worker separado usando a mesma base de código do serviço analysis.
- [ ] Reivindicar tarefa com operação atômica e lease renovável.
- [ ] Usar identificador da execução no lease para impedir worker antigo de sobrescrever resultado de uma execução nova.
- [ ] Recuperar tarefas com lease vencido e limitar a 3 tentativas para erros transitórios.
- [ ] Registrar erro permanente e permitir retry explícito controlado; nova versão de pipeline cria novo histórico.

#### Etapa 4.3 — Integrar YOLO

- [ ] Carregar YOLO11n uma vez por processo worker.
- [ ] Executar uma imagem por vez em CPU.
- [ ] Persistir classe, confiança e caixa delimitadora das detecções.
- [ ] Destacar vase e potted plant sem assumir que toda foto terá essas classes.
- [ ] Definir e documentar limiar configurável de confiança após ensaio, sem esconder detecções descartadas na avaliação.
- [ ] Manter a imagem original intacta; criar representação de caixas na interface ou derivada com autoria registrada.
- [ ] Registrar versão da biblioteca, nome dos pesos e hash do arquivo.

#### Etapa 4.4 — Integrar Tesseract

- [ ] Ler imagem com tratamento de orientação, escala e contraste quando necessário.
- [ ] Executar OCR na imagem inteira, mesmo que YOLO não encontre vaso.
- [ ] Opcionalmente acrescentar OCR no recorte do objeto, sem substituir silenciosamente o resultado completo.
- [ ] Persistir texto bruto, texto normalizado, confiança disponível e coordenadas.
- [ ] Procurar o padrão VASO seguido de número sem alterar automaticamente o cadastro do vaso.
- [ ] Classificar conferência em corresponde, diverge, ilegível ou ambíguo.
- [ ] Quando múltiplas etiquetas plausíveis existirem, retornar ambíguo.
- [ ] Tratar OCR vazio e ausência de objetos como resultados válidos, não como falha técnica.

#### Etapa 4.5 — Consolidar e testar

- [ ] Salvar resultado, duração, versões e referência à imagem/tarefa.
- [ ] Evitar que o término de um worker que perdeu lease sobrescreva resultado atual.
- [ ] Testar tarefa repetida e chamadas concorrentes.
- [ ] Interromper worker durante processamento e verificar recuperação.
- [ ] Simular indisponibilidade temporária da API de mídia.
- [ ] Testar imagem ilegível, divergente, sem texto e sem vaso.
- [ ] Medir acerto da etiqueta com numerador/denominador e duração por imagem.
- [ ] Registrar exemplos de erro reais e limitações; não prometer 100% de precisão.
- [ ] Separar testes com mocks de integração com YOLO/Tesseract reais.

**Entregáveis:** API de análise, worker recuperável, resultados reais e relatório de avaliação do dataset.

**Critério de conclusão:** uma foto real é processada por ambas as ferramentas; o resultado fica persistido e consultável; interrupção não perde definitivamente a tarefa; os quatro estados de conferência são tratados.

### 8.7 Sprint 5 — Interface completa e fluxo integrado

**Objetivo:** permitir que alguém use e entenda a aplicação sem manipular banco ou terminal durante o fluxo principal.

#### Etapa 5.1 — Construir navegação e consultas

- [ ] Implementar layout simples com Flask/Jinja2 e conteúdo em português.
- [ ] Criar painel com total de medições, fotos e tarefas por estado.
- [ ] Criar lista de medições com filtros por vaso e intervalo.
- [ ] Criar lista de fotos com paginação e status.
- [ ] Mostrar unidades, fuso e origem simulada claramente.
- [ ] Adicionar gráfico somente se o fluxo principal já estiver concluído.

#### Etapa 5.2 — Implementar upload e análise na interface

- [ ] Criar formulário de foto com vaso, horário com fuso e origem.
- [ ] Apresentar limites e mensagens de validação compreensíveis.
- [ ] Depois do upload bem-sucedido, solicitar análise pela API.
- [ ] Se solicitar análise falhar, manter a foto e exibir opção de tentar novamente; não repetir upload automaticamente.
- [ ] Exibir queued/running/succeeded/failed com traduções adequadas.
- [ ] Atualizar status por recarga ou polling moderado, sem exigir WebSocket.
- [ ] Implementar retry de falha e reprocessamento versionado, mantendo histórico.

#### Etapa 5.3 — Criar detalhe da coleta

- [ ] Mostrar foto original, identificação do vaso e horários de captura/upload.
- [ ] Consultar medição correlacionada por HTTP e mostrar valores e unidades.
- [ ] Mostrar método de associação e diferença em segundos ou milissegundos.
- [ ] Mostrar ausência de correspondência e alerta temporal quando aplicáveis.
- [ ] Mostrar detecções e caixas; apresentar OCR bruto e texto normalizado.
- [ ] Mostrar conferência da etiqueta e versão da análise.
- [ ] Explicar que foto comum não valida temperatura/umidade do sensor.
- [ ] O serviço web não consulta diretamente MongoDB ou S3 dos outros serviços.

#### Etapa 5.4 — Permissões e falhas visíveis

- [ ] Ocultar ações de escrita para leitor, preservando verificação real na API.
- [ ] Mostrar sessão expirada e permitir novo login.
- [ ] Mostrar serviço temporariamente indisponível sem apagar dados já exibidos.
- [ ] Garantir timeout em chamadas entre serviços para não deixar página indefinidamente pendurada.
- [ ] Passar request_id entre web e APIs para investigar falhas.
- [ ] Testar todas as telas com dados vazios, normais e com erros.

#### Etapa 5.5 — Teste de ponta a ponta

- [ ] Entrar como operador, consultar medições, enviar foto, analisar e abrir detalhe.
- [ ] Conferir uma etiqueta correspondente e uma divergente.
- [ ] Entrar como leitor e comprovar bloqueio de escrita também por chamada direta à API.
- [ ] Confirmar que o navegador só acessa o endereço do Nginx.
- [ ] Confirmar que não há credenciais em HTML, logs ou arquivos públicos.
- [ ] Documentar como reproduzir o cenário completo.

**Entregáveis:** interface navegável e teste de ponta a ponta com os serviços reais.

**Critério de conclusão:** o usuário consegue percorrer o fluxo principal sem acessar diretamente bancos ou S3, entendendo os estados, as medições e os resultados.

### 8.8 Sprint 6 — Robustez, documentação e entrega acadêmica

**Objetivo:** deixar o projeto reproduzível, demonstrável e explicável na disciplina.

#### Etapa 6.1 — Operação e observabilidade

- [ ] Adicionar healthchecks de processo e prontidão por dependência.
- [ ] Diferenciar liveness de readiness para não reiniciar continuamente um processo saudável por falha externa.
- [ ] Padronizar logs com serviço, request_id, operação, status e duração.
- [ ] Remover senhas, tokens e dados sensíveis dos logs.
- [ ] Documentar timeouts, número de tentativas e recuperação do worker.
- [ ] Medir uso de CPU/RAM e duração no computador de demonstração.

#### Etapa 6.2 — Executar a matriz de falhas

- [ ] Parar auth e mostrar bloqueio seguro de chamadas protegidas.
- [ ] Parar SeaweedFS e mostrar falha de upload sem falso sucesso.
- [ ] Parar worker, enfileirar tarefa e mostrar retomada posterior.
- [ ] Reiniciar API de medições e confirmar persistência.
- [ ] Repetir requisições e confirmar idempotência nos cenários definidos.
- [ ] Demonstrar consistência eventual: foto existe enquanto análise ainda está pendente.
- [ ] Registrar quais falhas são recuperadas e quais exigem intervenção.

#### Etapa 6.3 — Backup e restauração

- [ ] Criar procedimento que pare escritores e worker antes do backup consistente.
- [ ] Exportar MongoDB e copiar bancos SQLite fechados ou por mecanismo seguro de backup.
- [ ] Copiar objetos S3 com manifesto e hashes; não copiar parcialmente arquivos internos do SeaweedFS em uso.
- [ ] Preservar credenciais/configuração necessárias separadamente e sem colocá-las no Git.
- [ ] Restaurar em volumes novos, sem sobrescrever a única cópia existente.
- [ ] Conferir contagens, abertura de fotos, hashes e consultas de resultados.
- [ ] Documentar restauração e comando de retomada.
- [ ] Manter reset destrutivo separado do fluxo normal; não executar `down -v` como rotina.

#### Etapa 6.4 — Reprodutibilidade e referências

- [ ] Recriar ambiente em diretório/volumes limpos conforme README.
- [ ] Fixar dependências Python e imagens Docker testadas.
- [ ] Preparar imagens, modelos e idiomas para apresentação sem internet após instalação inicial.
- [ ] Testar efetivamente essa execução sem acesso externo, e não apenas supor que funcionará.
- [ ] Completar `docs/FONTES.md` e avisos de licença.
- [ ] Conferir autoria/permissão de cada foto e origem de cada trecho adaptado.
- [ ] Registrar uso de assistência de IA e revisão humana conforme regra da disciplina.
- [ ] Conferir repositório privado atualizado, criar e enviar a tag final validada e preparar pacote local de entrega sem segredos.

#### Etapa 6.5 — Preparar a entrega

- [ ] Finalizar README com instalação, configuração, inicialização, simulação, testes, backup e solução de problemas.
- [ ] Criar `docs/ARQUITETURA.md` com componentes, comunicação e propriedade dos dados.
- [ ] Criar `docs/API.md` e arquivos OpenAPI correspondentes.
- [ ] Criar `docs/RELATORIO_TECNICO.md` com problema, requisitos, escolhas, resultados e limites.
- [ ] Criar `docs/DEMONSTRACAO.md` com roteiro e cenário de contingência.
- [ ] Criar `docs/TESTES.md` com comandos, ambiente, resultados e testes não executados.
- [ ] Finalizar `docs/DEPENDENCIAS_E_EXECUCAO.md` e ensaiar seus passos em ambiente limpo.
- [ ] Criar `docs/RELATORIO_FINAL_DE_CUMPRIMENTO.md` conforme a seção 9.5, cobrindo cada sprint, requisito, evidência e pendência.
- [ ] Conferir concordância entre relatório final, checklist das sprints, código implementado e resultados dos testes.
- [ ] Entregar ao usuário os caminhos do guia, do relatório final, do README e do repositório.
- [ ] Atualizar `docs/STATUS.md` e registrar pendências reais.
- [ ] Ensaiar apresentação do começo ao fim no computador que será usado.
- [ ] Preparar respostas sobre microsserviços, OAuth, proxy reverso, série temporal, S3, falhas parciais e consistência eventual.

**Entregáveis:** sistema reproduzível, guia de dependências e execução, relatório final de cumprimento, documentação, evidências de testes, backup restaurado e roteiro acadêmico.

**Critério de conclusão:** ambiente limpo reproduz o projeto, dados sobrevivem e podem ser restaurados, referências estão completas e a demonstração funciona com limitações explicitamente descritas. O guia e o relatório final foram entregues e correspondem ao estado real do projeto.

## 9 Controle de execução e conclusão

### 9.1 Definição comum de pronto

Uma sprint só está concluída quando:

- [ ] O código da funcionalidade executa no ambiente descrito.
- [ ] Os testes pertinentes foram executados e seus resultados registrados.
- [ ] Erros importantes encontrados foram corrigidos ou declarados como bloqueio.
- [ ] APIs e mudanças de configuração estão documentadas.
- [ ] O guia `docs/DEPENDENCIAS_E_EXECUCAO.md` reflete as dependências, configuração e comandos alterados nesta sprint.
- [ ] Fontes e versões de novos recursos externos estão registradas.
- [ ] Não há credenciais ou dados indevidos nos arquivos versionados.
- [ ] O status da sprint e o próximo passo foram atualizados.

Estados permitidos: `não iniciada`, `em andamento`, `bloqueada`, `concluída`. Documentação escrita não equivale a funcionalidade implementada; teste escrito não equivale a teste executado.

### 9.2 Formato do registro de cada sprint

Criar `docs/sprints/sprint-XX.md` contendo:

1. Objetivo e estado atual.
2. Etapas executadas, relacionadas às caixas deste plano.
3. Arquivos criados ou alterados.
4. Comandos para reproduzir.
5. Testes executados e resultados reais.
6. Evidências e limitações do ambiente.
7. Decisões técnicas e fontes acrescentadas.
8. Pendências e próximo passo.
9. Branch, hash do commit e situação do envio ao GitHub.

### 9.3 Mudanças e continuidade

Mudanças de detalhes de implementação que preservem o escopo podem ser realizadas e registradas pelo Codex. Mudança de banco, protocolo, modelo ou redução de requisito precisa de justificativa explícita em `docs/decisions/`, com impacto e alternativa.

O usuário autorizou **executar todas as Sprints 0 a 6 em sequência, a partir de uma única solicitação**. Começar na Sprint 0, validar a etapa, registrar evidências e seguir para a próxima sem pedir “posso continuar?” a cada sprint. As sprints permanecem como organização técnica e checkpoints; não são pausas obrigatórias de aprovação.

Executar tudo de uma vez significa uma sequência contínua de implementação, testes e documentação, não escrever tudo sem validar. Corrigir falhas antes de declarar concluídas as funcionalidades afetadas. Se surgir bloqueio externo inevitável, como autenticação GitHub, instalação no host que exija intervenção ou fotos não disponíveis, registrar o bloqueio e continuar todas as tarefas independentes. Não marcar uma sprint bloqueada como concluída apenas para avançar.

Manter `docs/STATUS.md` atualizado para retomar após interrupção de sessão ou limite do ambiente, sem recomeçar o trabalho. Solicitar intervenção somente para o bloqueio que realmente a exija. Ao terminar todo o trabalho executável, produzir o relatório consolidado exigido na seção 9.5, mesmo que existam pendências; nesse caso, o resultado geral será parcial ou bloqueado, nunca conclusão fictícia.

Se faltar prazo, cortar primeiro gráfico opcional, refinamento visual e conveniências. Não remover silenciosamente OAuth real, Docker, Nginx, persistência, correlação temporal, Tesseract ou YOLO.

### 9.4 Versionamento no GitHub durante todas as sprints

- [ ] Criar uma branch por sprint, como `sprint/01-autenticacao`, a partir da base atualizada.
- [ ] Fazer commits pequenos e coerentes com mensagens que expliquem as mudanças.
- [ ] Atualizar documentação, fontes e testes junto do código relacionado.
- [ ] Revisar diferenças e executar os testes pertinentes antes de integrar à `main`.
- [ ] Integrar apenas trabalho validado. Pull request é recomendado para revisão em equipe, sem representar requisito adicional do professor.
- [ ] Enviar commits ao repositório privado ao fechar cada sprint. Registrar explicitamente quando um envio falhar e houver commits apenas locais.
- [ ] Registrar branch e hash do commit de conclusão em `docs/sprints/sprint-XX.md`.
- [ ] Não usar force push nem apagar histórico remoto automaticamente para resolver conflitos.
- [ ] Na Sprint 6, criar e enviar a tag `v1.0.0` no commit final validado.
- [ ] Testar instalação e demonstração a partir de um clone novo do repositório.
- [ ] Informar repositório e commit/tag de referência na entrega acadêmica.

**Limites:** criar e enviar código ao repositório privado faz parte do plano. Torná-lo público, convidar colaboradores ou publicar a aplicação exige decisão específica do usuário. Não configurar implantação automática. Versionamento no GitHub não substitui backup de bancos, fotos e volumes.

### 9.5 Relatório final obrigatório de cumprimento

Ao encerrar a execução completa, criar **`docs/RELATORIO_FINAL_DE_CUMPRIMENTO.md`** e entregar o caminho/link ao usuário. Markdown é o formato padrão solicitado. Esse arquivo deve responder: **o que foi cumprido em cada sprint e como o projeto atende às informações recebidas sobre o trabalho?**

Criar o relatório com base no código, no histórico e nos testes realmente executados. Não preenchê-lo previamente como se o projeto já estivesse pronto. Atualizar o registro de evidências durante o desenvolvimento para não depender da memória ao terminar.

#### Estrutura obrigatória

1. **Identificação e resultado geral**: data, versão do plano, repositório, branch, commit de código avaliado e ambiente; informar se está concluído, parcial ou bloqueado. Informar separadamente o commit que contém o relatório, quando aplicável, evitando uma referência circular ao próprio commit.
2. **Resumo do que foi entregue**: serviços, telas, bancos, processamento, arquivos de documentação e cenário de demonstração.
3. **Tabela de todas as sprints**: objetivo, tarefas previstas, entregas reais, estado, evidências, testes e pendências. Incluir as Sprints 0, 1, 2, 3, 4, 5 e 6, inclusive uma eventualmente não executada.
4. **Checklist detalhado por etapa**: relacionar cada tarefa do plano à implementação e à sua evidência, ou justificar por que está pendente/não aplicável. Não basta dizer “Sprint 2 concluída” sem mostrar o que foi feito.
5. **Matriz dos requisitos do trabalho**: ligar cada informação/requisito a serviços e arquivos, demonstração, teste e estado. Diferenciar exigências relatadas, escolhas do grupo e decisões de arquitetura.
6. **Testes e validações**: comandos, ambiente, data, resultado, falhas corrigidas e testes não executados. Separar mocks, integração real, interface e avaliação real de OCR/YOLO.
7. **Dependências e reprodução**: apontar para `DEPENDENCIAS_E_EXECUCAO.md`, resumir versões testadas, recursos usados e comandos necessários para iniciar a demonstração.
8. **GitHub e entregáveis**: URL, commits enviados, situação do remoto, tag quando criada e caminhos dos documentos. Se o push falhou, indicar que os arquivos existem apenas localmente.
9. **Fontes externas e autoria**: relacionar `FONTES.md`, modelos, fotos, bibliotecas, adaptações e licenças.
10. **Limitações e pendências**: problema, impacto, motivo, evidência e ação necessária. Diferenciar bloqueio externo, funcionalidade incompleta e teste ainda não realizado.
11. **Roteiro de verificação pelo usuário/professor**: passos para demonstrar o atendimento dos requisitos e reproduzir os resultados.

#### Matriz mínima de atendimento

| Item a verificar | Evidência exigida no relatório |
| --- | --- |
| Serviços próprios em Python | Pastas, runtime e código de cada serviço |
| Microsserviços | Processos/contêineres separados, responsabilidades e chamadas HTTP |
| Login e autorização OAuth reutilizados | Fluxo real, PKCE, permissões e proteção de medições e mídia |
| Docker e Nginx | Compose, Dockerfiles, configuração do proxy e acesso pela entrada única |
| Banco não relacional e série temporal | Coleção temporal, campos de tempo e consultas reais |
| Independência do Victor | Simulador, parâmetros e execução sem sensor físico |
| Fotografias e armazenamento | S3 privado, metadados, download autorizado e persistência |
| Alternativa ao MinIO | SeaweedFS adotado e justificativa como escolha autorizada do projeto |
| Comparação pelo tempo | Algoritmo, janela, diferença temporal e testes dos casos de borda |
| Tesseract e YOLO | Execuções reais, versões, resultados e exemplos de falha |
| Uso da identificação extraída | Resultado persistido, conferência de etiqueta e tela de consulta |
| Recursos usados da internet | Fontes, versões, licenças e autoria identificadas |
| Repositório GitHub | URL, primeiro envio, commits por sprint e situação final |
| Guia de dependências e funcionamento | Arquivo entregue e ensaio de reprodução |
| Entrega conforme sprints | Todas as etapas mapeadas a resultado ou pendência |

#### Regras de evidência

- Estados por tarefa: `cumprido e validado`, `implementado sem validação`, `parcial`, `não cumprido`, `bloqueado` ou `não aplicável com justificativa`.
- Uma funcionalidade não vira “cumprida e validada” só porque o arquivo correspondente existe.
- Citar caminhos, testes e resultados concretos, sem inventar logs, métricas, prints ou commits.
- Não declarar que o professor aprovou o projeto; demonstrar atendimento ao escopo relatado e às escolhas registradas.
- Se houver pendências, ainda entregar o relatório final da execução com o estado real. Não ocultar falhas sob a expressão “tudo concluído”.
- Não criar a tag de entrega final validada se os critérios de conclusão não tiverem sido alcançados; registrar versão de trabalho e pendências.

## 10 Testes e critérios de aceitação final

| Área | Evidência exigida |
| --- | --- |
| OAuth | Login com PKCE real; state inválido, verifier errado, redirect URI diferente e código reutilizado rejeitados. |
| Permissões | 401 sem token, 403 por escopo insuficiente, token expirado e revogado recusados. |
| Persistência | Medições, fotos e resultados continuam acessíveis após parada e reinício. |
| Tempo | Mesmo vaso; correspondência exata; janela de 5 s inclusiva; empate; falta de correspondência; fuso validado. |
| Ingestão | Repetição, concorrência e falha entre gravação e confirmação não geram duas leituras visíveis. |
| Imagens | S3 privado; hash preservado; JPEG/PNG verificado; limites aplicados; upload parcial reconciliável. |
| Análise | Modelo e OCR reais; falha transitória reprocessada; tarefa recuperada após queda; sem texto não é erro técnico. |
| Integração | Navegador acessa só Nginx; APIs comunicam por HTTP; sem acesso direto a dados de outro serviço. |
| Recuperação | Backup restaurado em novos volumes; contagens e hashes conferidos. |
| Reprodutibilidade | Versões fixadas; origem de modelos conhecida; demonstração preparada sem internet. |

### Roteiro sugerido de demonstração

1. Mostrar os contêineres e explicar o papel de cada serviço. 2. Fazer login como operador. 3. Gerar ou carregar as medições simuladas. 4. Enviar foto com etiqueta. 5. Acompanhar análise e mostrar correspondência temporal. 6. Mostrar etiqueta divergente ou ilegível. 7. Entrar como leitor e demonstrar recusa de escrita. 8. Interromper worker, criar tarefa e mostrar recuperação. 9. Reiniciar ambiente e demonstrar persistência.

### O que explicar na disciplina

Separação de responsabilidades, comunicação HTTP, autenticação e autorização centralizadas, falhas parciais, consistência eventual do processamento, idempotência e diferença entre tempo do evento e tempo de chegada. A indisponibilidade do auth evidencia uma dependência central; não esconder esse limite.

Relatório deve distinguir testes unitários com mocks de integração com serviços reais e de qualidade do modelo em fotos. Registrar tempo e memória no computador utilizado, sem prometer desempenho de produção.

## 11 Fontes e identificação de recursos externos

Criar docs/FONTES.md desde a primeira sprint. Para cada recurso, registrar nome, URL, versão ou commit, data de acesso, finalidade, localização no projeto, licença e modificações. Citar a fonte também no comentário do trecho adaptado quando houver código copiado ou modificado. Referências abaixo foram consultadas para este plano em 13 de novembro de 2026.

R1  MinIO — Estado do projeto original e distribuição comunitária.
[Documentação oficial](https://github.com/minio/minio)

R2  SeaweedFS — Alternativa S3 comunitária; conferir LICENSE da versão fixada.
[Documentação oficial](https://github.com/seaweedfs/seaweedfs)

R3  Authlib — Implementação do servidor OAuth e integrações Python.
[Documentação oficial](https://docs.authlib.org/en/stable/oauth2/authorization-server/)

R4  MongoDB — Séries temporais e limitações das coleções.
[Documentação oficial](https://www.mongodb.com/docs/v8.0/core/timeseries-collections/)

R5  IETF RFC 9700 — Práticas de segurança OAuth e escolha do fluxo.
[Documentação oficial](https://www.rfc-editor.org/rfc/rfc9700.html)

R6  Docker Compose — Serviços, redes e volumes.
[Documentação oficial](https://docs.docker.com/compose/)

R7  Tesseract — OCR e documentação do mecanismo.
[Documentação oficial](https://tesseract-ocr.github.io/tessdoc/)

R8  Ultralytics YOLO11 — Modelo pré treinado escolhido; registrar pesos e hash.
[Documentação oficial](https://docs.ultralytics.com/models/yolo11/)

R9  NGINX — Proxy reverso e encaminhamento HTTP.
[Documentação oficial](https://docs.nginx.com/nginx/admin-guide/web-server/reverse-proxy/)

R10  Licença Ultralytics — Condições de uso do código e dos modelos; não basta citar a fonte.
[Documentação oficial](https://www.ultralytics.com/license)

### Regras de atribuição na implementação

Identificar também Flask, Jinja2, PyMongo, boto3, Pillow, pytesseract, PyTorch, pytest, servidor WSGI e imagens Docker realmente adotados. Usar fotos próprias ou autorizadas e manter manifesto. Identificar uso de IA no desenvolvimento e revisão humana, conforme a regra acadêmica aplicável; não atribuir ao grupo a criação de bibliotecas ou pesos prontos.

Adotar distribuição acadêmica compatível com AGPL para a integração Ultralytics e incluir licença e avisos correspondentes após verificar a versão usada. Manter o repositório privado durante o desenvolvimento e documentar as obrigações de disponibilização de código conforme a licença e a forma de entrega, sem torná-lo público automaticamente. Citação acadêmica e cumprimento de licença são obrigações distintas; documentar também MongoDB e demais componentes.

## 12 Instruções para o Codex e próximos passos

### Regras permanentes de execução

- Ler este plano e as instruções locais antes de alterar arquivos. Preservar trabalho existente. Registrar o plano em docs/PLANO_MESTRE.md e o andamento em docs/STATUS.md.

- Executar as Sprints 0 a 6 em sequência na mesma solicitação, com verificações entre etapas e sem pausas de aprovação por sprint. Não substituir OAuth por um JWT caseiro nem substituir inferência real por resposta fixa na demonstração.

- Fixar dependências após verificar compatibilidade. Não inventar resultados de testes, versão disponível, origem de imagem ou precisão do modelo.

- Não depender do Victor, de sensor físico ou de serviço pago. A aplicação roda localmente sem contas externas; somente o versionamento no GitHub exige acesso à conta do usuário. Segredos locais de desenvolvimento são gerados e ficam fora do Git.

- Se faltar foto real, usar recurso com licença documentada para ensaio ou fixture sintética explicitamente identificada; registrar a necessidade de fotos próprias para a avaliação final.

- Não ampliar para Kubernetes, treinamento de modelos, nuvem ou cadastro público. Mudanças de arquitetura exigem registrar motivo, impacto e alternativa em docs/decisions/.

- Ao encontrar bloqueio de ambiente, continuar as partes independentes e relatar exatamente o que não foi executado. Solicitar intervenção somente quando não houver alternativa autorizada.

### Comando inicial para copiar e enviar

```text
Leia integralmente PLANO_MESTRE_SISTEMAS_DISTRIBUIDOS.md e as instruções da pasta atual. Implemente o projeto completo, executando todas as Sprints 0 a 6 em sequência. Não pare ao finalizar a Sprint 0 e não peça autorização para começar cada sprint. Faça checkpoints, testes e correções ao longo da execução, preservando arquivos e dados existentes.

Use Python, Flask, Authlib, OAuth 2.0 Authorization Code com PKCE e Client Credentials para máquinas, MongoDB, SeaweedFS S3, Nginx, Docker Compose, YOLO11n e Tesseract, com sensores simulados. Cumpra os requisitos e as etapas detalhadas do plano, sem substituir integrações reais por respostas fixas.

Crie ou reutilize o repositório privado correto no GitHub, configure origin, faça commits e envie o trabalho conforme as regras do plano. Não torne o repositório público, não publique a aplicação, não use serviços pagos e não apague volumes ou dados existentes.

Crie docs/DEPENDENCIAS_E_EXECUCAO.md desde a Sprint 0. Inclua todas as dependências e versões testadas, requisitos do computador, instalação, configuração, variáveis de ambiente, comandos de execução, funcionamento dos serviços, uso, testes, backup e solução de problemas. Atualize esse guia durante todo o desenvolvimento e valide seus passos ao final.

Mantenha docs/PLANO_MESTRE.md, docs/STATUS.md, docs/FONTES.md e os registros de cada sprint atualizados. Se houver bloqueio externo inevitável, registre exatamente o que falta e continue as tarefas independentes. Não invente execução ou resultado de teste. Se a sessão for interrompida, registre o ponto de retomada para continuar sem recomeçar.

Ao terminar todo o trabalho executável, gere docs/RELATORIO_FINAL_DE_CUMPRIMENTO.md. Relacione todas as sprints e tarefas ao que foi implementado e testado, e todos os requisitos relatados do trabalho às evidências no projeto. Informe arquivos, comandos, resultados reais, fontes, versões, GitHub e pendências. Diferencie implementado de validado. Se algo não puder ser concluído, entregue o relatório com estado parcial ou bloqueado, sem afirmar que terminou tudo.

Na resposta final, forneça os caminhos do guia, relatório final e README, a URL do repositório e as instruções para iniciar o sistema. Não encerre apenas com um plano ou resumo de intenção: execute a implementação autorizada até o limite real do ambiente e documente o resultado.
```

### Continuidade após cada sprint

Validar, corrigir, registrar evidências, atualizar o guia de execução, versionar e seguir para a próxima sprint automaticamente. Não aguardar revisão manual de rotina para prosseguir. Ao final da Sprint 6, entregar o relatório consolidado; se houver bloqueio que impeça conclusão, entregar diagnóstico preciso e relatório parcial com ponto de retomada.

### Informações que ainda podem ser acrescentadas

Data de entrega, integrantes e divisão de tarefas, máquina de apresentação e exigências formais do professor. São informações de planejamento e apresentação; não bloqueiam a construção da base técnica definida aqui.


## Apêndice A — Todas as informações originais trazidas pelo usuário

Esta seção preserva o relato fornecido na conversa, incluindo dúvidas, informações de colegas, exemplos e a orientação posterior. As falas de terceiros são informações relatadas pelo usuário, não transcrições verificadas diretamente com o professor. A grafia original foi mantida nos blocos abaixo.

### A.1 Contexto e resumo inicial

> Preico fazer um trabalho para máteria de Sistemas Distribuidos, só que ele n foi explicado muito bem, vou de falra as inforamçoes que tenho para te informar
>
> Resumo do que precisa ser feito no projeto (ESSA PARTE QUE FALA DE VICTOR E QUERO TENTAR FAZER SEM PRECISDAR PEDIR COISA PARA ELE):
> - nós vamos criar um banco de dados não relacional com série de dados temporal(real do sensor que ele tem no trabalho com o Victor ou simulada)
> - ⁠para acessar esse banco ele quer que a gente utilize um micro serviço de login e autenticação. Iremos reutilizar isso no segundo banco de dado
> - ⁠esses dados serão comparados, pelo tempo em que eles foram retirados, com fotos, tiradas ao mesmo tempo que os dados, em um segundo banco de dados(MinIO específico para fotos)
> - ⁠Por algum motivo que eu não entendi sinceramente, ele quer que essas fotos passem por ocr tesserat e YoLo para identificar dados na foto, como por exemplo identificar um texto preto em um vaso branco.
> Eu não entendi o que é para fazer com a identificação disso, tipo para onde isso iria, se só mostraria para o usuário ou algo assim

### A.2 Nginx

> Tem alguns detalhes referentes a essa informação, coisas que o professor falou sem explicar direito tb
>
> Para o trabalho: nginx proxy reverso

### A.3 Relato do aluno que já estava fazendo o trabalho

> Tem um mlk que ele tá para se foramr ai já tava fazendo o trabalho, olha o que ele falou:
> falas dele "Eu. Ele tinha pedido pra fazer um projeto usando microsserviços e autorização oAuth. Eu tô fazendo um crud básico de um e-commerce, com login, cadastro, coisas assim. Ele não me passou muito além disso não. Ah, e ele tbm quer que use docker"

**Interpretação registrada:** o aluno relatou CRUD de e-commerce, login e cadastro no projeto dele. Isso não obriga este grupo a criar e-commerce ou cadastro público. Este plano mantém login e cria usuários por preparação administrativa local.

### A.4 Informação recebida sobre MinIO

> Outras informções que descobrimos: "Aparentemente o MinIO que o professor queria que a gente usasse nem tá mais disponível.  mas tava vendo aqui e tem umas versões forkadas e tal. Vou levar para ele terça e ver como proceder"

**Tratamento:** o relato fica preservado, mas a solução escolhida é SeaweedFS comunitário por autorização posterior para escolher a alternativa. Não depender de forks do MinIO nem da conversa mencionada para iniciar.

### A.5 Interpretação inicial do escopo e exigência de Python e referências

> Pelo o que eu entendi o trablho e isso tudo que eu falei,  o projeto até então é qqr coisa q use microsserviços, oAuth e docker, apenas
>
> LEMBRANDO QUE O IMPORTANTE É CADA GRUPO USAR UMA LINGUAGEM, NO MEU É PYNTHON ENTÃO TEM QUE VER MICROSSERVIÇOS PARA PYTHON E TUDO QUE PRECISAR USAR DA INTERNET TEM QUE IDENTIFICAR QUE TÁ USANDO DE ALGUMA FORMA PARA O TRABALHO

**Tratamento:** todos os serviços próprios são Python. Bibliotecas, infraestrutura, modelos e fontes são identificados. HTML/CSS dos templates e arquivos de configuração não substituem a linguagem principal do grupo. Nginx, banco, armazenamento, Docker e o mecanismo OCR são ferramentas integradas, não implementações próprias em outra linguagem.

### A.6 Autorização para definir o projeto e criar o plano

> ISso aqui ele vai deixar a nossa escolha, então já vamos começar o projeto com a melhor maneira que vc acha, faça o plano geral desse projeto para construir ele todo e eu vou botar o codex para começar a fazer ele, divide o projeto em sprint e cria um doc com todas as informações que eu te dei do rpojeto
>
> Antes de ampliar, faltam três definições do professor: se sensores e imagens são obrigatórios para vocês, qual implementação de OAuth ele espera e qual alternativa ao MinIO aceita.

**Decisões adotadas:** incluir sensores simulados e imagens; OAuth 2.0 Authorization Code com PKCE e Client Credentials para máquinas; SeaweedFS como alternativa S3 ao MinIO. Não apresentar essas escolhas como exigências originais do professor.

### A.7 Formato final solicitado

> cara eu quero em MD e quero que nele tenha todas as informções que eu te falei do trabalho tudo que eu te falei e e fala todas as etapas das sprints do projeto que tem que fazer

**Atendimento:** este arquivo Markdown contém o relato integral, a arquitetura escolhida, as regras de implementação e as sete sprints com etapas, listas de tarefas, entregáveis e critérios de conclusão.

### A.8 Inclusão do repositório no GitHub

> inclua nesse plano a parte de criar um repositorio no github

> me dá o md com isso tb

**Atendimento:** etapa 0.2.1 para criação e primeiro envio, seção 9.4 para versionamento contínuo e instruções do Codex ajustadas. Esta atualização modifica o plano; o repositório será criado durante a implementação.

### A.9 Execução completa e documentação final

> faz o seguinte adiconar no projeto todas as dependencias e o que precisa para rodar ele e como funciona em um arquivo dele. outra coisa eu vou botar ele para rodar e se feito tudo de uma vez e quero que quando acabar me gere um md ou doceuemnto falando tudo que foi cumprindo de acordor com as sprints e as informaç~eos do que temos que fazer no trabalho

**Atendimento:** guia obrigatório `docs/DEPENDENCIAS_E_EXECUCAO.md`; execução contínua das Sprints 0 a 6; relatório obrigatório `docs/RELATORIO_FINAL_DE_CUMPRIMENTO.md`, com matriz de requisitos, sprints, tarefas, testes e pendências. A instrução anterior de parar após a Sprint 0 foi substituída. Esses dois arquivos serão preenchidos com dados reais pelo Codex durante a implementação; não são provas de trabalho já realizado neste plano.

## Apêndice B — Especificações complementares para evitar ambiguidades

### B.1 Matriz de rastreabilidade

| Informação ou necessidade | Decisão no projeto | Onde construir | Evidência final |
| --- | --- | --- | --- |
| Dados temporais não relacionais | MongoDB time series | Sprint 2 | Leituras por vaso e intervalo |
| Não depender do Victor | Simulador reproduzível | Sprints 0 e 2 | Cenário executa sem hardware |
| Login reutilizado nos dois armazenamentos | Auth central e APIs com escopos | Sprint 1 | Medições e fotos recusam acesso indevido |
| Fotos relacionadas pelo tempo | captured_at e correlação com tolerância | Sprint 3 | Casos de igualdade, empate e ausência |
| MinIO para imagens com liberdade para alternativa | SeaweedFS S3 privado | Sprints 0 e 3 | Bytes persistidos e download autorizado |
| Texto preto em vaso branco | Etiqueta VASO 01 legível por OCR | Sprint 4 | Texto extraído real e comparação |
| YOLO | Modelo de detecção pré treinado | Sprint 4 | Classes e caixas reais, inclusive falhas |
| Destino dos dados identificados indefinido | Persistir resultados e exibir no detalhe | Sprints 4 e 5 | Foto, medição, OCR e conferência juntos |
| Microsserviços | Serviços Python separados comunicando por HTTP | Sprints 0 a 6 | Contêineres e contratos independentes |
| OAuth | Fluxo padronizado com Authlib | Sprint 1 | Código, PKCE, token, introspecção e revogação |
| Docker | Compose, redes e volumes | Sprints 0 e 6 | Ambiente reproduzível |
| Nginx proxy reverso | Entrada única | Sprint 1 | Navegador acessa só o proxy |
| Linguagem Python | Flask e bibliotecas Python nos serviços próprios | Todas | Código e dependências identificados |
| Identificar tudo usado da internet | FONTES, referências e licenças | Todas | Registro completo conferido na Sprint 6 |

### B.2 Regras de autenticação entre componentes

- Auth autentica usuários e autoriza clientes. Cada API valida escopos; Nginx sozinho não substitui essa validação.
- Tokens de máquina representam clientes, não pessoas; manter client_id e tipo de principal nos resultados da introspecção.
- A emissão de token é restrita a recursos cadastrados para o cliente. A introspecção retorna os recursos permitidos para validação pela API.
- O operador usa token de usuário para iniciar análise. A API de análise pode encaminhar esse token à mídia para verificar acesso à imagem, desde que tenha media:read e destinatário compatível.
- Depois de autorizada e persistida a tarefa, o worker usa credencial de serviço restrita à leitura de mídia. Não salvar token de usuário dentro da tarefa.
- Como os dados são compartilhados por um único grupo, não existe segregação por organização nesta versão. Uma evolução multiusuário com dados privados exigiria autorização por objeto.
- Web entrega a imagem ao navegador por rota de mesma origem que busca o conteúdo autorizado na API; não precisa expor token no HTML.

### B.3 Casos temporais mínimos

| Foto | Leituras do mesmo vaso | Resultado esperado |
| --- | --- | --- |
| 14:30:00 | 14:30:00 | Correspondência exata |
| 14:30:03 | 14:30:00 e 14:30:10 | Escolher 14:30:00, diferença de 3 s |
| 14:30:05 | 14:30:00 e 14:30:10 | Empate; escolher anterior, diferença de 5 s |
| 14:30:06 | Somente 14:30:00 | Sem correspondência na janela de 5 s |
| 14:30:00 | Leitura nesse horário de outro vaso | Não associar |
| 14:30:20 | Mesmo capture_id em 14:30:00 | Vínculo por ID com alerta de divergência temporal |

Os horários da tabela são ilustrativos no mesmo fuso. Na API, devem conter data e offset; internamente são normalizados para UTC.

### B.4 Formato do registro de fontes

Criar uma entrada por recurso realmente utilizado:

```markdown
### Nome do recurso
- Tipo: biblioteca, imagem Docker, modelo, fotografia, documentação ou código adaptado
- Autor ou organização:
- URL oficial ou origem:
- Data de acesso:
- Versão, tag, commit ou hash:
- Licença e avisos aplicáveis:
- Finalidade no projeto:
- Arquivos ou serviços onde foi usado:
- O que o grupo modificou ou implementou:
```

Referenciar documentação consultada, mesmo quando o código for escrito pelo grupo. Para fotos próprias, registrar autor e autorização; para simulação, registrar algoritmo, seed e parâmetros. A documentação acadêmica deve distinguir autoria do grupo, código de terceiros e auxílio de IA.

### B.5 Contratos complementares

Além dos endpoints principais da seção 6, documentar:

- `GET /api/medicoes/vases` para listar vasos.
- `GET /api/medicoes/readings/{measurement_id}` para detalhe da leitura.
- `GET /api/midia/images` e `GET /api/midia/images/{image_id}` para lista e metadados.
- `GET /api/analises/jobs` com filtro image_id para histórico de análises.
- `POST /api/analises/jobs/{job_id}/retry` para uma tarefa falha, com controle de tentativa e idempotência.
- Endpoints internos de healthcheck, sem exposição de segredos.

Retentativa da mesma tarefa usa o mesmo registro quando a versão não mudou. Uma nova versão de pipeline cria novo registro e preserva o anterior. Mudança de parâmetros relevantes altera a versão ou hash de configuração. O status de uma foto pronta no S3 é diferente do status da análise; não misturar essas duas máquinas de estado.

### B.6 Propriedade dos dados e restrições operacionais

- Measurements é dono de vasos, leituras e controles de ingestão.
- Media é dono de metadados e objetos S3.
- Analysis é dono de tarefas, leases e resultados; API e worker pertencem ao mesmo serviço lógico e podem compartilhar seu banco.
- Auth é dono de usuários, clientes, códigos e tokens.
- Web é dono apenas de suas sessões; monta a tela consultando APIs.
- Nenhum componente deve receber credencial administrativa global do MongoDB para a operação normal.
- O sistema não possui transação atômica envolvendo todos os serviços. Falhas parciais devem produzir estados recuperáveis e mensagens honestas.
- A garantia de idempotência é limitada ao cenário implementado e testado. Com a coleção temporal, controlar serialização no serviço, confirmação durável de escrita e recuperação antes de reexecutar uma chave. Não escalar múltiplos escritores sem reavaliar essa garantia.
- A apresentação em um único host demonstra processos e serviços separados, não alta disponibilidade de infraestrutura.
