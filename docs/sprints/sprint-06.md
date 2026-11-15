# Sprint 6 — Robustez e entrega

Estado: **em andamento**. Registro consolidado em 14/11/2026 a partir dos arquivos, histórico e evidências reais.

## Etapas e implementação

6.1 logs/readiness/inventários; 6.2 falhas e recuperação; 6.3 backup/restauração; 6.4 locks/fontes/reprodução; 6.5 guia, contratos, roteiro, relatório e matriz.

Arquivos: scripts/backup.py; scripts/failure_tests.py; scripts/recovery_tests.py; scripts/offline_reproduction.py; docs/.

Cada tarefa individual está transcrita e classificada em [MATRIZ_TAREFAS.md](../MATRIZ_TAREFAS.md). O plano original foi preservado. “Em andamento” indica aceitação parcial, não ausência de implementação.

## Validação

failures.json, recovery.json, restore.json, pytest.txt, browser.txt e offline-reproduction.json: reprodução em clone/volumes novos aprovada com backend isolado da internet e imagens/pesos preparados.

Comandos reproduzíveis em [TESTES.md](../TESTES.md) e [DEPENDENCIAS_E_EXECUCAO.md](../DEPENDENCIAS_E_EXECUCAO.md). Os arquivos citados acima ficam em docs/evidencias/. Resultados de testes locais, HTTP, navegador e inferência são distintos; não foram intercambiados como evidência.

## Versionamento, decisões e continuidade

15/11/2026: conjunto fotográfico autorizado e montagens IA entregues; relatório de avaliação/limiares, 16 detalhes ensaiados no Edge, etiquetas imprimíveis e guia de coleta/ensaio do grupo. A falta de 12 fotografias autorizadas está resolvida; o ensaio humano e etiquetas físicas continuam explicitamente pendentes. Commit posterior identificado pelo histórico.

Segunda revisão após `28e17ad`: [REVISAO_02.md](../REVISAO_02.md). Corrigidos estouros de inteiros/paginação e o executor da avaliação; ampliados testes OAuth e avaliação com tarefas novas. Evidências desta rodada em `docs/evidencias/revisao-02/`, preservando as anteriores.

Revisão adicional após `63b9adf`: [REVISAO_E_CORRECOES.md](../REVISAO_E_CORRECOES.md). Validação ampliada de entradas e imagens, preservação parcial do detalhe durante falhas e repetição das suítes de recuperação. Saídas reais e códigos de retorno em `docs/evidencias/revisao/summary.json`. Alterações versionadas em commit posterior, sem substituir os checkpoints históricos.

Checkpoint: d3e9b25; f77170f. Branch: sprint/06-entrega, integrada em main. Enviado ao repositório privado https://github.com/rychardssilva/projeto-sistemas-distribuidos, com integração linear na main. As correções e evidências finais aparecem em commits posteriores aos checkpoints; o checkpoint sozinho não comprova todos os testes posteriores.

Decisões: [001-arquitetura.md](../decisions/001-arquitetura.md); fontes e licenças: [FONTES.md](../FONTES.md). Guia atualizado na consolidação. Não houve pausa de aprovação entre sprints; documentação individual foi consolidada ao final da execução.

Pendências / ponto de retomada: Tag v1.0.0 não criada enquanto o conjunto fotográfico final e revisão/ensaio humano estiverem pendentes. Pacotes Debian inventariados, sem espelho apt imutável; preservar imagens preparadas.

