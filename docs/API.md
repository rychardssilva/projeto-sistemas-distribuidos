# APIs do Observatório Ambiental

Entrada local: http://127.0.0.1:8080. Contrato em [openapi.json](openapi.json). Todas as APIs de domínio exigem token OAuth e escopos correspondentes. Rotas de preparação administrativa não são públicas.

| Método e rota | Função |
|---|---|
| GET /api/medicoes/sites | Lista locais monitorados; estufa-01, estufa-02 e estufa-03 são preparados pelo bootstrap. |
| POST /api/medicoes/readings | Recebe local, sensor, horário com fuso, temperatura do ar, umidade relativa, pressão e origem simulada. |
| GET /api/medicoes/readings | Filtra por site_id, from/to, limit e offset. |
| GET /api/medicoes/readings/{id} | Consulta leitura imutável. |
| GET /api/medicoes/nearest | Procura leitura do mesmo site_id em janela inclusiva de 60 segundos (um minuto), priorizando capture_id. |
| POST /api/midia/images | Multipart image, site_id, captured_at, source e capture_id opcional; JPEG/PNG até 10 MiB e 20 MP. |
| GET /api/midia/images | Lista fotos e seus estados de armazenamento. |
| GET /api/midia/images/{id}/content | Recupera bytes privados com conferência de hash. |
| DELETE /api/midia/images/{id} | Exclui arquivo e análises associadas; exige media:write e analysis:write. Repetir uma exclusão concluída retorna 204. |
| DELETE /api/analises/images/{id}/jobs | Remove trabalhos de uma foto marcada como deleting; exige analysis:write e acesso de leitura à foto. Usada na coordenação da exclusão pela API de mídia. |
| POST /api/analises/jobs | Solicita processamento para image_id na versão disponível. |
| GET /api/analises/jobs/{id} | Estado e resultado: objetos, caixas, pontuações e texto OCR genérico. |
| POST /api/analises/jobs/{id}/retry | Retoma falha dentro do limite de tentativas. |

Leituras usam temperature_c de −40 a 85, humidity_pct de 0 a 100 e pressure_hpa de 300 a 1100. Pressure_hpa é obrigatório; não há conversão implícita de Pa. Escopos são measurements/media/analysis:read ou :write. Idempotency-Key é obrigatório em ingestão e upload; conflito retorna 409. Campos desconhecidos e valores inválidos retornam 400. As fontes de leitura são simulated, simulated_scenario e influxdb. Somente o cliente OAuth collector pode enviar a origem influxdb. O conector opcional consulta InfluxDB 2 e importa pela API; não há conexão direta com hardware.

GET/POST /auth/register oferece cadastro com username, password, password_confirm, role (operador/leitor) e csrf. Sucesso redireciona ao login do perfil escolhido. Operadores recebem escrita nos dados compartilhados. Duplicidade: 409; limite de tentativas: 429. Login OAuth usa PKCE, consentimento e token opaco. Introspecção é interna. Contas e espelho SQLite preservam a configuração anterior.

Detalhes de migração, modelos, unidades e histórico: [monitoramento ambiental](MONITORAMENTO_AMBIENTAL.md).

A exclusão marca a foto como `deleting`, remove os trabalhos de análise, apaga o objeto S3 e remove os metadados da cena. Fica apenas um marcador técnico `deleted`, com identificador e impressão de idempotência, oculto das consultas normais. Falhas intermediárias permitem tentar a exclusão novamente. O worker não recria trabalhos removidos. A interface oferece confirmação e proteção CSRF; leitores não podem excluir.

Usuários possuem `id` UUID como chave primária e `username` único. O `sub` dos tokens pessoais na introspecção é o ID, não o nome de login. Tokens de aplicação continuam identificando o cliente OAuth.

A interface usa seletor de data e hora da captura e não exibe deslocamentos de fuso. A Web interpreta esse campo como horário local do Rio de Janeiro e converte automaticamente para o contrato das APIs, que continua exigindo instantes com fuso.

A tolerância temporal padrão é de 60 segundos em ambos os sentidos; continua exigindo o mesmo local e escolhe a leitura mais próxima. A interface apresenta somente palavras OCR com confiança de pelo menos 80/100 e conteúdo alfanumérico, ocultando a seção quando vazia. A regra também se aplica aos resultados antigos; o retorno original e as versões continuam disponíveis pela API para diagnóstico. A filtragem reduz ruído, sem garantir que todo texto restante esteja correto.
