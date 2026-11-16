> Escopo atual: BME280 simulado, pressão em hPa e análise de cenas. Consulte [a especificação atual](MONITORAMENTO_AMBIENTAL.md). Critérios anteriores de etiquetas são históricos.

# Testes e evidências

**Escolha de perfil no cadastro:** 38 testes locais aprovados. Incluem operador com escopos de escrita, leitor sem escrita, rejeição de perfil desconhecido e campos de escopo arbitrários ignorados. Fluxos reais de cadastro, confirmação, login OAuth e permissões visuais conferidos para ambos os perfis no Edge. Evidências em `evidencias/cadastro-perfis/`; testes locais em `evidencias/pytest.txt`. Contas de teste preservadas. Os seis avisos de depreciação são da biblioteca Authlib.

**Cadastro e telas de acesso:** 35 testes locais aprovados, incluindo hash de senha, normalização de nome, confirmação, CSRF, duplicidade concorrente, limite de tentativas e bloqueio de escrita para novas contas. Passaram também 19 verificações de integração e o teste existente de navegador. `scripts.registration_browser_test` verificou cadastro real, confirmação, login OAuth da nova conta e apresentação móvel sem rolagem horizontal. Capturas e registros em `evidencias/cadastro/`; saída dos testes locais em `evidencias/pytest.txt`.

**Ensaio fotográfico de 15/11/2026:** 16/16 tarefas reais concluídas (12 fotos autorizadas + 4 adaptações IA). Etiquetas nas adaptações: 3/4 estados corretos; originais sem padrão VASO: 12/12 estados de ausência corretos. Detecção nas originais anotadas: TP=5, FN=2, FP=0, TN=4; uma incerta excluída. Limiares 0,10/0,25/0,40/0,60 comparados em 64 inferências. Navegador percorreu os 16 detalhes, conferiu origem editada, erro OCR preservado, bytes carregados, versão móvel e somente requisições ao Nginx. Também repetidos 25 testes locais e 19 smoke após inclusão da origem digitally_edited. Evidências: photo-evaluation.json, photo-thresholds.json e fotos/. Não é ensaio humano nem precisão em etiquetas físicas.

**Segunda revisão:** [REVISAO_02.md](https://github.com/rychardssilva/projeto-sistemas-distribuidos/blob/8e2d2fb/docs/REVISAO_02.md), com saídas em `evidencias/revisao-02/`: 25 testes locais, 19 smoke, 42 casos de API, 12/12 fixtures com inferência nova, 10 falhas/reinícios, 5 recuperações, 5 verificações do pipeline e 4 da interface aprovados; Edge e verificações internas também aprovados. O controle negativo confirmou retorno de falha da avaliação diante de expectativa errada. As contagens seguintes são das rodadas anteriores.

Revisão adicional: [REVISAO_E_CORRECOES.md](https://github.com/rychardssilva/projeto-sistemas-distribuidos/blob/8e2d2fb/docs/REVISAO_E_CORRECOES.md). Executor: `.venv\Scripts\python -X utf8 -m scripts.review_suite`; saídas e códigos de retorno em `evidencias/revisao/`. A tabela abaixo registra a rodada original; a revisão acrescentou rejeição de identificadores de tipos incorretos, datas extremas, JPEG truncado e capture_id longo, além de falhas reais de dependências na tela de detalhe.

Resultado mais recente: **20 locais, 19 smoke, 35 casos de API, 12/12 fixtures, 10 falhas/reinícios, 5 recuperações, 5 verificações do pipeline e 4 da interface**, todos aprovados. Edge e verificações internas também aprovados; dez suítes com retorno zero. Backup/restauração e clone offline não foram repetidos nesta rodada.

Executados em 14/11/2026, Windows 11/Python 3.12.10 e contêineres Linux Docker Desktop. Não foram usadas respostas fixas para OAuth, persistência, S3 ou inferência.

| Comando | Resultado observado | Evidência |
|---|---|---|
| `.venv\Scripts\python scripts/test_local.py` | 19 testes aprovados; quatro avisos de depreciação da API de hooks da Authlib 1.6.5 | evidencias/pytest.txt |
| `.venv\Scripts\python -X utf8 -m scripts.smoke` | 19 verificações HTTP pelo Nginx aprovadas | evidencias/smoke.json |
| `.venv\Scripts\python -X utf8 -m scripts.evaluate` | 12/12 conferências esperadas nas fixtures sintéticas; inferência e OCR reais | evidencias/evaluation.json |
| `.venv\Scripts\python -X utf8 -m scripts.real_photo_test` | Foto CC0 processada; nenhuma detecção YOLO acima de 0,25; duração observada 4,449 s | evidencias/real-photo.json |
| `.venv\Scripts\python -X utf8 -m scripts.failure_tests` | 10 verificações de falha/reinício aprovadas | evidencias/failures.json |
| `.venv\Scripts\python -X utf8 -m scripts.recovery_tests` | 5 verificações aprovadas, inclusive SIGKILL durante execução e recuperação na segunda tentativa | evidencias/recovery.json |
| `.venv\Scripts\python -X utf8 -m scripts.internal_checks` | S3 anônimo 403; hash correto; time series real; 120 leituras do simulador e zero IDs duplicados | evidencias/internal.json |
| `.venv\Scripts\python -X utf8 -m scripts.api_edges` | 19 verificações aprovadas: limites 10 MiB/20 MP, valores inválidos, associação temporal e concorrência em uploads/tarefas | evidencias/api-edges.json |
| `.venv\Scripts\python -X utf8 -m scripts.pipeline_lifecycle` | 5 verificações aprovadas: media indisponível durante processamento, retomada e nova versão com histórico preservado | evidencias/pipeline-lifecycle.json |
| `.venv\Scripts\python -X utf8 -m scripts.offline_reproduction` | Clone privado em volumes novos; requisição externa bloqueada no web; cenário e 19 verificações smoke aprovados | evidencias/offline-reproduction.json |
| `.venv\Scripts\python -X utf8 -m scripts.browser_test` | Edge headless: login, painel, detalhe, tabela em 390 px sem overflow horizontal do documento | evidencias/browser.txt e screenshots PNG |
| `python -m scripts.backup backup` e `restore ... --project sd-restore-validation2` | Backup consistente restaurado; contagens coincidem e hashes dos 15 objetos conferidos | evidencias/restore.json |

Os testes locais de OAuth usam Authlib e SQLite reais com cliente Flask em processo; não substituem o teste HTTP separado, que também passou. Testes do domínio são unitários determinísticos; a avaliação de OCR usa o mecanismo e pesos reais. Screenshot não é prova de autorização: a recusa também foi testada por requisição HTTP.

O cenário contém 120 leituras do simulador; testes adicionais criam registros identificados por sensores de teste. No backup validado havia 124 leituras, 124 controles de ingestão, 2 vasos, 18 metadados de mídia e 15 tarefas. Três metadados failed correspondem às falhas S3 observadas durante desenvolvimento; não foram apagados nem apresentados como prontos. Novos ensaios podem aumentar essas contagens.

Falhas encontradas e corrigidas: número incorreto de placeholders SQLite na emissão de código; tratamento de erros OAuth; alocação inicial do SeaweedFS maior que volume.max; atualização DNS do Nginx após recriação; diretório persistente explícito do filer; espera autenticada na restauração MongoDB. A troca do usuário do sandbox para o host causou sete erros de permissão nos temporários pytest; o executor agora usa diretório exclusivo, sem apagar caches antigos, e os 18 testes passaram.

Limites de validação: a concordância 12/12 é apenas das imagens sintéticas, não precisão em fotos físicas. Há uma fotografia real autorizada, sem etiqueta VASO e com falso negativo YOLO. Não houve ensaio humano com a máquina/equipe final de apresentação. O manifesto de 12 fotos físicas e a revisão humana acadêmica continuam pendentes.

A reprodução offline usa imagens/pesos previamente preparados. Serviços próprios e bancos ficam na rede backend interna; somente Nginx possui rede frontend para o acesso publicado no host. A primeira tentativa bloqueou também a porta local no Docker Desktop; o ajuste de rede foi validado em novo clone/volumes. Não significa instalar dependências sem internet nem desconectar a rede do computador inteiro.
