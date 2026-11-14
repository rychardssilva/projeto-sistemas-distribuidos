# Sprint 2 — Medições temporais e simulador

Estado: **concluída**. Registro consolidado em 14/11/2026 a partir dos arquivos, histórico e evidências reais.

## Etapas e implementação

2.1 bancos/vasos/time series/controle; 2.2 escrita imutável, filtros e paginação; 2.3 simulador seed 42 e 120 medições; 2.4 concorrência, recuperação e persistência.

Arquivos: services/measurements/app.py; simulator/run.py; common/domain.py; infra/mongo/init.js.

Cada tarefa individual está transcrita e classificada em [MATRIZ_TAREFAS.md](../MATRIZ_TAREFAS.md). O plano original foi preservado. “Em andamento” indica aceitação parcial, não ausência de implementação.

## Validação

internal.json, smoke.json, api-edges.json, recovery.json, failures.json: 120 leituras de cenário, replay/concor­rência sem duplicação, recuperação de confirmação e reinício.

Comandos reproduzíveis em [TESTES.md](../TESTES.md) e [DEPENDENCIAS_E_EXECUCAO.md](../DEPENDENCIAS_E_EXECUCAO.md). Os arquivos citados acima ficam em docs/evidencias/. Resultados de testes locais, HTTP, navegador e inferência são distintos; não foram intercambiados como evidência.

## Versionamento, decisões e continuidade

Checkpoint: da5a3c5. Branch: sprint/02-medicoes. Enviado ao repositório privado https://github.com/rychardssilva/projeto-sistemas-distribuidos, com integração linear na main. As correções e evidências finais aparecem em commits posteriores aos checkpoints; o checkpoint sozinho não comprova todos os testes posteriores.

Decisões: [001-arquitetura.md](../decisions/001-arquitetura.md); fontes e licenças: [FONTES.md](../FONTES.md). Guia atualizado na consolidação. Não houve pausa de aprovação entre sprints; documentação individual foi consolidada ao final da execução.

Pendências / ponto de retomada: Escritor único com threads e mutex; não aumentar processos/réplicas sem rever serialização. Testes adicionam leituras identificadas, além das 120 do simulador.

