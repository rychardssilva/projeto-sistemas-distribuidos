# APIs do Observatório Ambiental

Entrada local: http://127.0.0.1:8080. Contrato em [openapi.json](openapi.json). Todas as APIs de domínio exigem token OAuth e escopos correspondentes. Rotas de preparação administrativa não são públicas.

A [entrada técnica do sensor](CONEXAO_SENSOR.md) é separada, na porta opcional 8088: `POST /sensor/readings` usa credencial técnica Bearer própria; `POST /api/v2/write` usa token InfluxDB restrito ao bucket de entrada. Não fornecem acesso às APIs de usuários/fotos/consulta. HTTP aceita um objeto ou até 100 leituras JSON (256 KiB), campos configuráveis e horário original; a resposta confirma persistência e informa os IDs estáveis. MQTT é uma assinatura de saída e não uma rota Web.

Na consulta de medições, `sort=newest` (padrão) ordena da captura mais recente à mais antiga; `sort=oldest` faz o inverso. A ordenação considera todo o período antes de aplicar `offset` e `limit`, com desempate estável por ID. A tela Consultas usa `tab=measurements` ou `tab=photos`, mostra dez registros por página e mantém filtros compartilhados. `measurements_offset` e `photos_offset` guardam páginas independentes; somente a aba selecionada é carregada. A ordenação das medições não altera as estatísticas nem a ordem dos gráficos.

| Método e rota | Função |
|---|---|
| POST /api/analises/jobs/latest | Consulta a análise mais recente de até 12 fotografias em lote; exige analysis:read. include_result inclui somente texto OCR e detecções para a consulta por período. |
| GET /api/medicoes/sites | Lista locais monitorados; estufa-01 até estufa-05 são exemplos preparados pelo bootstrap. |
| POST /api/medicoes/readings | Recebe local, sensor, horário com fuso, temperatura do ar, umidade relativa, pressão e origem simulada. |
| GET /api/medicoes/readings | Filtra por site_id, from/to, limit e offset. |
| GET /api/medicoes/readings/{id} | Consulta leitura imutável. |
| GET /api/medicoes/nearest | Procura leitura do mesmo site_id em janela inclusiva de 600 segundos (dez minutos), priorizando capture_id. |
| POST /api/midia/images | Multipart image, site_id, source e capture_id opcional; captura EXIF ou captured_at de cenário; JPEG/PNG até 10 MiB e 20 MP. |
| GET /api/midia/images | Lista fotos e seus estados de armazenamento. |
| GET /api/midia/images/{id}/content | Recupera bytes privados com conferência de hash. |
| DELETE /api/midia/images/{id} | Exclui arquivo e análises associadas; exige media:write e analysis:write. Repetir uma exclusão concluída retorna 204. |
| DELETE /api/analises/images/{id}/jobs | Remove trabalhos de uma foto marcada como deleting; exige analysis:write e acesso de leitura à foto. Usada na coordenação da exclusão pela API de mídia. |
| POST /api/analises/jobs | Solicita processamento para image_id na versão disponível. |
| GET /api/analises/jobs/{id} | Estado e resultado: objetos, caixas, pontuações e texto OCR genérico. |
| POST /api/analises/jobs/{id}/retry | Retoma falha dentro do limite de tentativas. |
| PUT /api/analises/jobs/{id}/ocr-review | Revisão humana de uma análise concluída: JSON com `text` (até 5000 caracteres, vazio permitido) e `revision` (0 na primeira edição). Somente usuário operador, não clientes técnicos. Responde 409 se outro operador já atualizou a revisão. |

A revisão fica em `ocr_review`, com texto, data, identificador do operador e número da revisão; `ocr_review_history` preserva as edições. O resultado automático em `result` não é alterado. Galeria, dashboard, Consultas e detalhe exibem a revisão identificada como manual; leitores podem consultar, mas não editar. Cada versão de análise tem sua própria revisão, sem transferir correções automaticamente para outra execução. Os gráficos e a associação temporal não são alterados pela edição de texto. A atualização automática do detalhe aguarda enquanto o formulário de revisão estiver aberto.

Leituras usam temperature_c de −40 a 85, humidity_pct de 0 a 100 e pressure_hpa de 300 a 1100. Pressure_hpa é obrigatório; não há conversão implícita de Pa. Escopos são measurements/media/analysis:read ou :write. Idempotency-Key é obrigatório em ingestão e upload; conflito retorna 409. Campos desconhecidos e valores inválidos retornam 400. As fontes simuladas são simulated e simulated_scenario; leituras reais usam influxdb, sensor_http ou sensor_mqtt. As APIs consultam nosso InfluxDB 2 OSS. A ingestão autenticada recebe simulações; quando existe InfluxDB acessível, o coletor pode consultá-lo com token de leitura e gravar localmente com origem influxdb. Também aceitamos envio HTTP, MQTT e escrita no nosso bucket de entrada. Todos preservam o horário da medição. Não há conexão direta com hardware. A configuração e os limites de retomada estão em INFLUXDB.md.

GET/POST /auth/register oferece cadastro com username, password, password_confirm e csrf, criando somente leitor. Pedidos de role diferente de leitor retornam 403. Duplicidade: 409; limite de tentativas: 429. A concessão de operador é feita por outro operador na página /users, ou pelo comando interno set-role. Login OAuth usa PKCE e JWT HS256 de 900 segundos. A introspecção interna valida assinatura, emissor, audiência, tempo e revogação. Contas continuam usando UUID e espelho SQLite.

Detalhes de migração, modelos, unidades e histórico: [monitoramento ambiental](MONITORAMENTO_AMBIENTAL.md).

A exclusão marca a foto como `deleting`, remove os trabalhos de análise, apaga o objeto S3 e remove os metadados da cena. Fica apenas um marcador técnico `deleted`, com identificador e impressão de idempotência, oculto das consultas normais. Falhas intermediárias permitem tentar a exclusão novamente. O worker não recria trabalhos removidos. A interface oferece confirmação e proteção CSRF; leitores não podem excluir.

Usuários possuem `id` UUID como chave primária e `username` único. O `sub` dos tokens pessoais na introspecção é o ID, não o nome de login. Tokens de aplicação continuam identificando o cliente OAuth.

O campo manual de cenário usa seletor de data e hora e não exibe deslocamentos de fuso. A Web interpreta esse campo como horário local do Rio de Janeiro e converte automaticamente para o contrato das APIs, que continua exigindo instantes com fuso.

Fotos próprias agora extraem `DateTimeOriginal` do EXIF. O parâmetro manual `captured_at` não substitui o EXIF e só é necessário para cenários de desenvolvimento sem metadados. Foto própria sem data retorna `400 capture_metadata_missing`. A resposta registra `captured_at_source` como `exif` ou `manual_scenario`. O horário de envio não substitui a captura.

GET /api/midia/images aceita `site_id`, `from`, `to`, `limit` e `offset`, filtrando pela captura. Períodos invertidos retornam 400 em fotos e medições. A Web `/consulta` reúne as consultas por período em calendários locais, incluindo todo o último dia.

O pipeline `scene-yolov8n-enhanced-ocr-v8` prioriza cup, vase e potted plant. Compara preparações das placas corrigidas de perspectiva, incluindo limiarização adaptativa e Otsu. Sem texto legível nos recortes, localiza grupos de traços claros e tenta OCR geral na imagem e, em fotos grandes, em quadrantes sobrepostos. Separa letras claras de fundos coloridos pelo menor canal RGB, com contraste ajustado e remoção de traços finos. Fragmentos alfabéticos com até dois caracteres precisam reaparecer na mesma posição em outra tentativa; números de etiquetas são preservados. Não completa palavras nem usa listas de marcas esperadas.

`ocr_mode` distingue `target_regions` de `scene_fallback`; `ocr_target_regions` e `ocr_scene_regions` registram as regiões tentadas. A alternativa geral não inventa detecções YOLO. Mantém o filtro de confiança, elimina repetições e usa limite total de tempo; sem texto confiável, o resultado continua vazio. Isso não garante leitura correta em toda fotografia. Tesseract 5.5.4 é compilado de fonte oficial com SHA256 fixado no Dockerfile.

A tolerância temporal padrão é de 600 segundos em ambos os sentidos; continua exigindo o mesmo local e escolhe a leitura mais próxima. A interface apresenta somente palavras OCR com confiança de pelo menos 80/100 e conteúdo alfanumérico, ocultando a seção quando vazia. A regra também se aplica aos resultados antigos; o retorno original e as versões continuam disponíveis pela API para diagnóstico. A filtragem reduz ruído, sem garantir que todo texto restante esteja correto.


## Dashboard, locais e Google Drive

| Método e rota | Permissão e finalidade |
|---|---|
| POST /api/medicoes/sites | measurements:write e identidade humana; cadastra local ou atualiza nome. |
| GET /api/medicoes/sites/{site_id} | measurements:read; valida um local cadastrado. |
| GET /api/medicoes/overview | measurements:read; filtros site_id/from/to, estatísticas completas e séries reduzidas para gráficos; limite de 50 mil leituras. |
| POST /api/medicoes/associations | measurements:read; associa de uma a doze fotos com uma única consulta da fonte. |
| GET/POST /api/midia/drive/config | media:write e identidade humana; configura conexão e destino. GET nunca retorna segredos. |
| POST /api/midia/drive/authorize | media:write e identidade humana; inicia OAuth Google com PKCE e estado vinculado ao operador. |
| POST /api/midia/drive/callback | media:write e identidade humana; consome estado uma única vez e guarda refresh token cifrado. |
| POST /api/midia/drive/disconnect | media:write e identidade humana; pausa a entrada e remove a conexão local. |
| GET /api/midia/drive/items | media:write e identidade humana; histórico paginado. |
| POST /api/midia/drive/items/{file_id}/retry | media:write e identidade humana; libera novas tentativas de uma importação com falha. |

Rotas internas `/drive/worker/*` exigem a identidade drive-importer e são bloqueadas na entrada Nginx. Configuração e comportamento completos: [GOOGLE_DRIVE.md](GOOGLE_DRIVE.md).

## Administração de usuários

`GET /auth/users` lista contas com paginação (`limit` padrão 20, máximo 100; `offset` padrão 0). Retorna `items`, `total`, `limit` e `offset`; cada item contém somente `id`, `username`, `role` e `is_current`.

`POST /auth/users/{user_id}/role` recebe somente `{"role":"operador"}` ou `{"role":"leitor"}` e retorna `id`, `username`, `role` e `changed`. Somente tokens pessoais de operadores com os seis escopos podem usar essas rotas. Tokens de aplicação não podem administrar pessoas. Token ausente, expirado ou revogado retorna 401; permissão insuficiente, 403; corpo inválido, 400; conta inexistente, 404; mudança do próprio perfil, 409.

Uma mudança revoga todos os tokens e códigos de autorização pendentes da conta afetada e atualiza o espelho local. A pessoa deve entrar novamente. Repetir o mesmo perfil não revoga o acesso. A página Web `/users` protege alterações com CSRF e apresenta erros na própria tela. O cadastro público continua criando somente leitores.
