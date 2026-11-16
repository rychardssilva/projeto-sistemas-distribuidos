> Escopo atual: BME280 simulado, pressão em hPa e análise de cenas. Consulte [a especificação atual](MONITORAMENTO_AMBIENTAL.md). Critérios anteriores de etiquetas são históricos.

# Relatório final de cumprimento — execução de implementação

## Identificação e resultado geral

**Estado atual em 15/11/2026:** conjunto de **12 fotografias autorizadas + 4 adaptações por IA** entregue e processado, com fontes, licenças, expectativas, resultados e comparação de limiares em [AVALIACAO_FOTOGRAFICA.md](AVALIACAO_FOTOGRAFICA.md). Isso encerra a falta de 12 fotos autorizadas para ensaio, mas não substitui etiquetas físicas fotografadas nem revisão/ensaio humano. As contagens e descrições da entrega inicial abaixo são históricas; a matriz de tarefas foi atualizada. As montagens tiveram 3/4 estados OCR corretos; o erro permaneceu registrado.

**Segunda revisão:** [REVISAO_02.md](https://github.com/rychardssilva/projeto-sistemas-distribuidos/blob/8e2d2fb/docs/REVISAO_02.md) registra limites numéricos/paginação corrigidos e validação do próprio executor de avaliação. Evidências desta rodada ficam em `evidencias/revisao-02/`; as rodadas anteriores permanecem registradas separadamente.

**Atualização após revisão solicitada pelo usuário:** [REVISAO_E_CORRECOES.md](https://github.com/rychardssilva/projeto-sistemas-distribuidos/blob/8e2d2fb/docs/REVISAO_E_CORRECOES.md) detalha defeitos reproduzidos, correções e nova rodada de testes. As contagens abaixo descrevem a entrega inicial; os resultados mais recentes estão em `evidencias/revisao/summary.json` e TESTES.md. O requisito de preservar dados exibidos durante indisponibilidade é parcial: o detalhe preserva seções disponíveis, mas não há cache geral das páginas.

Data: 14/11/2026, America/Sao_Paulo. Referência: plano mestre v4, integralmente preservado em `docs/PLANO_MESTRE.md` e no arquivo original. Repositório privado: https://github.com/rychardssilva/projeto-sistemas-distribuidos. Branch principal: `main`. Código funcional avaliado: `71b7a4b`, após o checkpoint `d3e9b25` e correção offline `f77170f`; o healthcheck adicional do worker e o commit que acrescenta este relatório são posteriores, verificáveis pelo histórico, evitando referência circular.

**Resultado: sistema funcional no ambiente local, com pendências de aceitação acadêmica. Não é conclusão integral de todos os itens do plano.** OAuth, MongoDB, SeaweedFS, inferência, interface, persistência e restauração foram executados de verdade. Não há respostas fixas substituindo integrações. O principal bloqueio da avaliação é o conjunto de 12 fotografias físicas com etiquetas: foram entregues 12 fixtures sintéticas identificadas e uma foto real CC0, não 12 fotografias do cenário final.

Ambiente: Windows 11 Pro, i5-13420H, aproximadamente 8 GB de RAM física, Docker Desktop 4.76.0/Engine 29.5.2/Compose 5.1.4, Python 3.12.10. Dados e limites em AMBIENTE.md. Não houve publicação da aplicação na internet, serviço pago ou remoção de volumes existentes.

## Entregas por sprint

| Sprint | Entrega real | Estado / limites | Evidências |
|---|---|---|---|
| 0 — preparação | Inspeção, plano preservado, configuração local, infraestrutura, dependências fixadas e repositório privado | Concluída quanto às provas técnicas; medições não representam requisitos mínimos homologados | AMBIENTE.md, compose.yaml, locks, evidencias/internal.json, pytest.txt, real-photo.json; commit e0f1125 |
| 1 — OAuth | Authlib Authorization Code/PKCE S256, Client Credentials, introspecção, revogação, sessões privadas e escopos por API | Funcional e validada no HTTP local; HTTPS não faz parte da implantação local e não foi ensaiado | services/auth, common/http.py, common/sessions.py, smoke.json, tests/test_auth.py; b88eae8 |
| 2 — medições | Dois vasos, time series real, filtros, associação temporal, simulador de 120 leituras e ingestão idempotente | Concluída no cenário de escritor único; não escalar processos sem redesenhar serialização | services/measurements, simulator, internal.json, api-edges.json, recovery.json; da5a3c5 |
| 3 — fotos | S3 privado, validação JPEG/PNG/tamanho, metadados, hash, idempotência, download e reconciliação | Fluxo principal validado; diagnóstico dry-run e retenção indefinida de órfãos, sem remoção automática | services/media, common/domain.py, smoke.json, failures.json, api-edges.json, recovery.json; aef835d |
| 4 — análise | Fila MongoDB, worker com lease renovável/posse, YOLO11n CPU, Tesseract por+eng, resultados persistidos e quatro estados OCR | Parcial: inferência, recuperação, mudança de versão e falha de media validadas; falta avaliação com 12 fotos físicas | services/analysis, manifests, evaluation.json, real-photo.json, recovery.json, pipeline-lifecycle.json; ed0cb73 |
| 5 — interface | Entrada/consentimento/saída, painel, filtros, galeria/upload, detalhe com associação/OCR/caixas, permissões | Fluxo principal validado por HTTP e Edge desktop/móvel; não há ensaio exaustivo de cada combinação de estado/versão | services/web, browser.txt, screenshots, smoke.json; 33bf63c |
| 6 — robustez/entrega | Matriz de falhas, recuperação de lease, backup/restauração em volumes novos, inventários, contratos e documentação | Parcial na aceitação final: falta conjunto fotográfico final e revisão/ensaio humano; tag v1.0.0 não criada | scripts, TESTES.md, restore.json, matriz de tarefas; d3e9b25 e f77170f |

Os registros individuais estão em `docs/sprints/sprint-00.md` até `sprint-06.md`. As sprints organizaram o trabalho; provas integradas foram consolidadas conforme os serviços ficaram disponíveis, sem pedir confirmação a cada etapa. Os registros detalhados foram consolidados nesta entrega, não se alega que toda documentação foi commitada em cada pequeno passo.

## Checklist completo de tarefas e etapas

O arquivo **[MATRIZ_TAREFAS.md](MATRIZ_TAREFAS.md)** transcreve **292 tarefas** das Sprints 0–6, identificando etapa, estado, código/evidência e ressalva. Ele integra este relatório. Estados conservadores distinguem testes específicos, implementação sem validação individual, atendimento parcial e itens opcionais não adotados. O plano original permanece com suas caixas originais; a matriz é o registro de cumprimento.

## Atendimento aos requisitos relatados

| Requisito / escolha | Implementação e demonstração | Situação |
|---|---|---|
| Linguagem Python | Cinco serviços Flask, simulador e ferramentas Python; HTML/CSS apenas nos templates | Atendido |
| Microsserviços | Contêineres separados, chamadas HTTP, bancos lógicos de propriedade exclusiva | Atendido; host único, sem alta disponibilidade |
| Login reutilizado nos dois armazenamentos | Auth central, token opaco, escopo/recurso verificado em medições/mídia/análise | Atendido com OAuth real, sem OIDC ou password grant |
| Docker e Nginx | Compose, Dockerfile, proxy com prefixos e somente porta loopback | Atendido |
| Banco não relacional temporal | MongoDB time series captured_at/meta, UTC, índices e consultas | Atendido |
| Independência do Victor | Gerador reproduzível seed 42, dois vasos, 120 leituras, modo rápido/tempo real | Atendido |
| Fotos e alternativa ao MinIO | SeaweedFS S3 privado, objetos íntegros e metadados MongoDB | Atendido conforme escolha autorizada |
| Comparação pelo tempo | capture_id prioritário com alerta; proximidade até 5 s; empate anterior e ID | Atendido, testes unitários e HTTP |
| Tesseract e YOLO | OCR e detector reais no worker; versões, hashes, duração e resultados persistidos | Atendido tecnicamente; avaliação fotográfica final parcial |
| Destino da informação extraída | Detalhe mostra foto, medição, delta, texto, detecções, caixas e conferência | Atendido |
| Recuperação/persistência | Reinícios, lease após SIGKILL, backup e restauração em novos volumes | Atendido nos cenários testados |
| Fontes e autoria | FONTES.md, NOTICE.md, LICENSE, inventários e manifestos | Entregues; revisão humana acadêmica pendente |
| GitHub | Repositório privado, main e branches de sprint enviadas, auditoria de segredos | Atendido; sem tag final enquanto aceitação estiver parcial |
| Guia e relatório | DEPENDENCIAS_E_EXECUCAO.md, este relatório, matriz e roteiro | Entregues |

## Testes executados e resultados

Comandos e detalhes completos em TESTES.md. Resumo das evidências reais:

- **19 testes locais**: Authlib/SQLite reais via cliente Flask; PKCE válido/incorreto, reutilização/expiração, senha incorreta, limite de tentativas, password grant rejeitado, revogação, escopos, CSRF/state, cookies, templates, tempo, números e imagens. Quatro avisos de depreciação Authlib registrados; não são falhas de teste.
- **19 verificações de fluxo HTTP** pelo Nginx: login/consentimento, leitor sem escrita, máquina sem acesso a mídia, ingestão concorrente, upload e hash, privacidade, análise real e logout.
- **19 casos adicionais de API**: timestamp sem fuso, NaN/booleanos/umidade inválidos, paginação, janela/empate/outro vaso, 10 MiB/20 MP, arquivos inválidos e concorrência de uploads/tarefas.
- **10 verificações de falhas/reinícios**: auth nega com 503, S3 indisponível não produz falso ready, reenvio recupera, worker parado mantém fila, reinício preserva leituras/fotos/resultados.
- **5 verificações de recuperação**: controle de ingestão pendente após escrita, confirmação de mídia interrompida, SIGKILL durante running, lease retomado na segunda tentativa e bloqueio do escritor antigo.
- **Avaliação real das 12 fixtures**: 12/12 conferências esperadas. Duração por imagem de 0,291 a 1,202 s na execução registrada. Não são 12 fotografias nem estimativa de precisão em campo.
- **Uma fotografia CC0 real**: YOLO e Tesseract executaram; detector retornou zero objetos no limiar 0,25, duração 4,449 s. O falso negativo foi preservado e documentado, não ocultado.
- **Edge headless**: login, painel, detalhe e tela móvel de 390 px sem overflow horizontal do documento. Screenshots em evidencias/.
- **Backup/restauração**: 124 leituras, 124 controles, 2 vasos, 18 metadados e 15 tarefas recuperados com contagens iguais; 15 objetos S3 conferidos por SHA-256. Volumes originais preservados. O backup foi feito antes dos testes adicionais, por isso contagens atuais podem ser maiores.

**Ciclo de vida do pipeline:** mais cinco verificações aprovadas, cobrindo retentativa após queda da API media, execução de versão nova e preservação de resultado anterior (`pipeline-lifecycle.json`).

**Reprodução em clone limpo:** aprovada em `docs/evidencias/offline-reproduction.json`, commit f77170f. Novos volumes, 120 medições e 19 verificações smoke, com saída externa dos serviços próprios bloqueada. Nginx possui rede frontend para publicar o acesso local. Imagens Docker, pesos e idiomas previamente preparados; não se promete instalação inicial sem internet ou ambiente totalmente sem acesso de rede do host.

## Falhas corrigidas e limites de implementação

Foram corrigidos: placeholders SQLite na gravação do código OAuth, tratamento estruturado de erros OAuth, capacidade inicial de volumes SeaweedFS, persistência explícita do filer, DNS dinâmico do Nginx, espera autenticada do MongoDB durante restore e permissão de temporários pytest após troca de contexto Windows. Nenhum erro foi apresentado como teste aprovado antes da correção.

Pontos parciais ou ainda sem ensaio específico:

1. **12 fotos físicas com etiquetas**: bloqueio do conjunto de avaliação final. Acrescentar fotos próprias/autorizadas com texto legível/difícil/divergente, sem vaso e múltiplas etiquetas, registrar expectativa/autoria e repetir avaliação. A infraestrutura já aceita os arquivos; não depende de sensor real nem do Victor.
2. **Qualidade do modelo**: limiar 0,25 é parâmetro de ensaio, não calibrado no conjunto final. A foto CC0 teve falso negativo. Não há promessa de 100% de acerto nem diagnóstico de planta.
3. **Configuração do pipeline**: deduplicação, retentativa após falha de media, mudança de versão e histórico foram testados. Ao mudar pesos/limiar/pré-processamento, o operador ainda deve mudar PIPELINE_VERSION; não existe migração automática da configuração.
4. **Reconciliação**: repara metadados após conferir hash, tem diagnóstico `--dry-run` e lista órfãos. Não remove objetos; retenção indefinida foi adotada para preservar dados.
5. **Observabilidade**: liveness/readiness das APIs e logs estruturados existem; worker usa estado/leases, logs e healthcheck Docker de processo, MongoDB e presença dos pesos. Não há benchmark sustentado nem monitoramento externo.
6. **Interface**: fluxo básico e móvel testados; matriz exaustiva de todas as combinações de falhas, estados e versões ainda não executada.
7. **Reprodução**: locks Python e tags/digests observados registrados. Pacotes Debian foram inventariados; não foi criado espelho imutável de apt, portanto reconstruções futuras podem atualizar revisões Debian. Preservar imagens preparadas para demonstração.
8. **Entrega humana**: faltam revisão do grupo, regras acadêmicas finais e ensaio com o professor/equipe. Não foi criada tag `v1.0.0`, pois isso sugeriria aceitação integral inexistente.

## Dependências, fontes e licenças

Instalação, versões testadas, variáveis, inicialização, diagnóstico e backup em **DEPENDENCIAS_E_EXECUCAO.md**. Dependências resolvidas em `requirements-base.lock` e `requirements-vision.lock`; inventários completos em evidencias/. PyTorch fica somente no worker; OCR inclui mecanismo e idiomas, não apenas wrapper.

Fontes oficiais, autores, licenças e adaptações em **FONTES.md**, **NOTICE.md** e **LICENSE**. Modelo YOLO11n oficial com SHA-256 fixado; fonte CC0 da foto documentada; fixtures identificadas como sintéticas. Auxílio de OpenAI Codex declarado. Código próprio sob AGPL-3.0-or-later; dependências mantêm licenças próprias. Distribuição acadêmica deve incluir código e avisos pertinentes; repositório não foi tornado público automaticamente.

## GitHub e entregáveis

Conta confirmada: `rychardssilva`; remoto: `https://github.com/rychardssilva/projeto-sistemas-distribuidos.git`; privado, branch padrão main. Commits e0f1125, b88eae8, da5a3c5, aef835d, ed0cb73, 33bf63c e d3e9b25 organizam os checkpoints; f77170f corrige o ensaio offline. Branches sprint/01 a sprint/06 foram enviadas. Não houve force push, alteração de visibilidade ou implantação pública.

Antes dos envios, `scripts/audit.py` conferiu arquivos versionados contra segredos gerados e proibiu .env, bancos, volumes, backups e pesos. Modelos permanecem no volume Docker. Fotos CC0/fixtures e screenshots pequenos foram incluídos com origem identificada. O relatório final e documentos complementares são enviados em commit posterior de documentação; consulte `git log -1` para seu hash, sem autorreferência circular.

Entregáveis principais: README.md, DEPENDENCIAS_E_EXECUCAO.md, RELATORIO_FINAL_DE_CUMPRIMENTO.md, MATRIZ_TAREFAS.md, ARQUITETURA.md, API.md/openapi.json, TESTES.md, FONTES.md, RELATORIO_TECNICO.md, DEMONSTRACAO.md e registros das sete sprints.

## Roteiro de execução e verificação

Com a configuração e imagens já preparadas neste computador:

```powershell
docker compose up -d --no-build
python scripts/bootstrap.py
docker compose run --rm simulator
```

Abra **http://127.0.0.1:8080**. Leia as credenciais apenas em `.local/credentials.txt`. Use operador para escrita e leitor para consulta. Consulte medições, envie fixture como dado sintético no relógio do cenário, atualize o detalhe e confira associação/OCR. Acesse a foto real CC0 e explique os limites do resultado. Para instalação limpa, siga README e guia, incluindo preparação do modelo.

Roteiro acadêmico detalhado em DEMONSTRACAO.md; comandos de testes e recuperação em TESTES.md e no guia. Parar com `docker compose stop` preserva dados. Não usar `down -v`. Retomada do trabalho: começar pela avaliação fotográfica pendente e pelos ensaios específicos listados, preservando as implementações já validadas.
