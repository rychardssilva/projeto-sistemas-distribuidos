# APIs do Observatório Ambiental

Entrada local: http://127.0.0.1:8080. Contrato em [openapi.json](openapi.json). Todas as APIs de domínio exigem token OAuth e escopos correspondentes. Rotas de preparação administrativa não são públicas.

| Método e rota | Função |
|---|---|
| GET /api/medicoes/sites | Lista locais monitorados; estufa-01, estufa-02 e estufa-03 são preparados pelo bootstrap. |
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

Leituras usam temperature_c de −40 a 85, humidity_pct de 0 a 100 e pressure_hpa de 300 a 1100. Pressure_hpa é obrigatório; não há conversão implícita de Pa. Escopos são measurements/media/analysis:read ou :write. Idempotency-Key é obrigatório em ingestão e upload; conflito retorna 409. Campos desconhecidos e valores inválidos retornam 400. As fontes de leitura são simulated e simulated_scenario. No modo influxdb, a API consulta diretamente o InfluxDB 2 sem importação e bloqueia ingestão; não há conexão direta com hardware.

GET/POST /auth/register oferece cadastro com username, password, password_confirm e csrf, criando somente leitor. Pedidos de role diferente de leitor retornam 403. Duplicidade: 409; limite de tentativas: 429. A concessão de operador é interna, pelo comando set-role. Login OAuth usa PKCE e JWT HS256 de 900 segundos. A introspecção interna valida assinatura, emissor, audiência, tempo e revogação. Contas continuam usando UUID e espelho SQLite.

Detalhes de migração, modelos, unidades e histórico: [monitoramento ambiental](MONITORAMENTO_AMBIENTAL.md).

A exclusão marca a foto como `deleting`, remove os trabalhos de análise, apaga o objeto S3 e remove os metadados da cena. Fica apenas um marcador técnico `deleted`, com identificador e impressão de idempotência, oculto das consultas normais. Falhas intermediárias permitem tentar a exclusão novamente. O worker não recria trabalhos removidos. A interface oferece confirmação e proteção CSRF; leitores não podem excluir.

Usuários possuem `id` UUID como chave primária e `username` único. O `sub` dos tokens pessoais na introspecção é o ID, não o nome de login. Tokens de aplicação continuam identificando o cliente OAuth.

O campo manual de cenário usa seletor de data e hora e não exibe deslocamentos de fuso. A Web interpreta esse campo como horário local do Rio de Janeiro e converte automaticamente para o contrato das APIs, que continua exigindo instantes com fuso.

Fotos próprias agora extraem `DateTimeOriginal` do EXIF. O parâmetro manual `captured_at` não substitui o EXIF e só é necessário para cenários de desenvolvimento sem metadados. Foto própria sem data retorna `400 capture_metadata_missing`. A resposta registra `captured_at_source` como `exif` ou `manual_scenario`. O horário de envio não substitui a captura.

GET /api/midia/images aceita `site_id`, `from`, `to`, `limit` e `offset`, filtrando pela captura. Períodos invertidos retornam 400 em fotos e medições. A Web `/consulta` reúne as consultas por período em calendários locais, incluindo todo o último dia.

O pipeline `scene-yolov8n-target-ocr-v4` filtra cup, vase e potted plant. OCR roda somente nos recortes; o resultado inclui `ocr_executed` e `ocr_regions`. Sem alvo, `ocr_words` fica vazio e OCR não é chamado. Tesseract 5.5.4 é compilado de fonte oficial com SHA256 fixado no Dockerfile.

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
