# Contratos HTTP

Cadastro de contas: `GET /auth/register` apresenta o formulário; `POST /auth/register` recebe `username`, `password`, `password_confirm`, `role` (operador ou leitor) e `csrf`. Sucesso redireciona com 303 para o fluxo de login do perfil escolhido; validação retorna 400, nome já usado 409 e limite de tentativas 429. A resposta é HTML. O servidor converte o perfil escolhido nas permissões predefinidas. Perfis desconhecidos são rejeitados e escopos arbitrários enviados são ignorados. Regras completas em `decisions/002-cadastro.md`.

Contrato legível por máquina: [openapi.json](openapi.json). O arquivo gerado foi preservado; alterações futuras no contrato devem ser atualizadas diretamente nele.

Entrada pública: `http://127.0.0.1:8080`. Prefixos `/api/medicoes/`, `/api/midia/`, `/api/analises/` removidos pelo Nginx; serviços internos escutam em 8000. Nginx resolve DNS Docker periodicamente, inclusive após recriação de contêiner.

Todas as rotas de domínio exigem `Authorization: Bearer <token opaco>`. Escopos seguem `measurements|media|analysis:read|write`. Sem token/inválido: 401; sem escopo/recurso: 403; auth/dependência indisponível: 503. Erros JSON: `{code,message,request_id}`. Listagens têm `items,total,limit,offset`, exceto vasos, que retorna `items`; limite padrão 20, máximo 100.

| Método e rota | Contrato |
|---|---|
| GET /api/medicoes/vases | Dois vasos de demonstração, cadastrados por seed |
| POST /api/medicoes/readings | JSON vase_id, sensor_id, captured_at, temperature_c, humidity_pct, source; capture_id opcional; Idempotency-Key obrigatório; 201/200; chave conflitante 409 |
| GET /api/medicoes/readings | Filtros vase_id, from/to ISO com fuso, limit, offset; ordem captura decrescente e ID |
| GET /api/medicoes/readings/{id} | Leitura imutável ou 404 |
| GET /api/medicoes/nearest | vase_id, captured_at, capture_id opcional, window opcional de 0 a 60 segundos; measurement ou null, method, delta_ms assinado, window_seconds, temporal_warning |
| POST /api/midia/images | Multipart image, vase_id, captured_at, source, capture_id opcional; Idempotency-Key obrigatório; JPEG/PNG até 10 MiB e 20 MP; 201/200 |
| GET /api/midia/images | Lista metadados; status de armazenamento separado da análise |
| GET /api/midia/images/{id} | Metadados e SHA-256 |
| GET /api/midia/images/{id}/content | Bytes após autorização e conferência do hash; 409 se não ready |
| POST /api/analises/jobs | JSON image_id e pipeline_version opcional; valida acesso à imagem pronta; 202 novo, 200 existente |
| GET /api/analises/jobs | Filtro image_id; histórico, contagens por estado e paginação |
| GET /api/analises/jobs/{id} | Estado, tentativas, erro técnico estruturado e resultado quando disponível |
| POST /api/analises/jobs/{id}/retry | Reenfileira failed com menos de três tentativas; 409 se limite esgotado; repetição não cria registro |

Temperatura sintética: −50 a 100 °C; umidade relativa: 0 a 100 %. NaN, infinito, booleanos numéricos, inteiros fora desses limites (inclusive com centenas de dígitos) e timestamps sem fuso são rejeitados com 400. Valores são limites de ensaio, não especificação de sensor físico. `offset` aceita de 0 a 9223372036854775807, intervalo do inteiro BSON usado pelo banco; valores maiores retornam 400 antes da consulta.

Os corpos de medições e tarefas devem ser objetos JSON. `vase_id` deve ser string cadastrada e `image_id` uma string UUID; objetos de consulta MongoDB não são aceitos como identificadores. `capture_id` tem limite de 128 caracteres também no upload. Datas cuja conversão UTC ou janela temporal ultrapasse o intervalo suportado retornam 400. JPEG/PNG devem permitir decodificação dos pixels; cabeçalho válido não basta.

`source=digitally_edited` identifica imagens modificadas digitalmente, inclusive inserção de etiquetas por IA. A interface mostra “Foto modificada digitalmente (teste)”; esse valor não deve ser usado para fotografias físicas inalteradas.

OAuth: `/auth/login`, `/auth/oauth/authorize`, `/auth/oauth/token`, `/auth/oauth/revoke` e `/auth/logout`. `client_secret_basic` na troca/revogação. Introspecção somente interna em `http://auth:8000/oauth/introspect`, bloqueada no Nginx. Login expira sem refresh token. Leitor deve escolher acesso de leitura; solicitação de escrita por leitor é rejeitada.

Healthchecks internos: `/health/live` verifica processo; `/health/ready` verifica dependências implementadas. Não expõem segredos; caminhos bloqueados no proxy. Todas as chamadas possuem timeouts; IDs de requisição são propagados no web e retornados em headers.
