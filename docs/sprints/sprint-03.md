# Sprint 3 — Fotografias e correlação temporal

Estado: **em andamento**. Registro consolidado em 14/11/2026 a partir dos arquivos, histórico e evidências reais.

## Etapas e implementação

3.1 S3/metadados/estados; 3.2 upload privado e validado; 3.3 correlação determinística; 3.4 falhas parciais/reconciliação; 3.5 casos temporais, limites e persistência.

Arquivos: services/media/app.py; common/domain.py; services/measurements/app.py; infra/seaweedfs/filer.toml.

Cada tarefa individual está transcrita e classificada em [MATRIZ_TAREFAS.md](../MATRIZ_TAREFAS.md). O plano original foi preservado. “Em andamento” indica aceitação parcial, não ausência de implementação.

## Validação

smoke.json, api-edges.json, failures.json, recovery.json: hash, privacidade, limites 10 MiB/20 MP, concorrência, recuperação e casos temporais.

Comandos reproduzíveis em [TESTES.md](../TESTES.md) e [DEPENDENCIAS_E_EXECUCAO.md](../DEPENDENCIAS_E_EXECUCAO.md). Os arquivos citados acima ficam em docs/evidencias/. Resultados de testes locais, HTTP, navegador e inferência são distintos; não foram intercambiados como evidência.

## Versionamento, decisões e continuidade

Checkpoint: aef835d. Branch: sprint/03-midia. Enviado ao repositório privado https://github.com/rychardssilva/projeto-sistemas-distribuidos, com integração linear na main. As correções e evidências finais aparecem em commits posteriores aos checkpoints; o checkpoint sozinho não comprova todos os testes posteriores.

Decisões: [001-arquitetura.md](../decisions/001-arquitetura.md); fontes e licenças: [FONTES.md](../FONTES.md). Guia atualizado na consolidação. Não houve pausa de aprovação entre sprints; documentação individual foi consolidada ao final da execução.

Pendências / ponto de retomada: Fluxo funcional validado, inclusive diagnóstico --dry-run. Reconciliação preserva órfãos indefinidamente; não existe limpeza automática. Não há transação distribuída S3/Mongo. Conferir tarefas conservadoramente marcadas sem validação específica na matriz.

