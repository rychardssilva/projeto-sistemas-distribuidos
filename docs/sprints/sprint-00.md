# Sprint 0 — Preparação e viabilidade

Estado: **concluída**. Registro consolidado em 14/11/2026 a partir dos arquivos, histórico e evidências reais.

## Etapas e implementação

0.1 ambiente inspecionado; 0.2 estrutura/plano/segredos/locks; 0.2.1 GitHub privado; 0.3 S3 e MongoDB reais; 0.4 OAuth/PKCE real; 0.5 inferência CPU; 0.6 arquitetura e fontes.

Arquivos: compose.yaml; Dockerfile; docs/AMBIENTE.md; requisitos/locks; scripts/configure.py.

Cada tarefa individual está transcrita e classificada em [MATRIZ_TAREFAS.md](../MATRIZ_TAREFAS.md). O plano original foi preservado. “Em andamento” indica aceitação parcial, não ausência de implementação.

## Validação

internal.json, pytest.txt e real-photo.json. S3 anônimo 403, time series real, OAuth e inferência executados.

Comandos reproduzíveis em [TESTES.md](../TESTES.md) e [DEPENDENCIAS_E_EXECUCAO.md](../DEPENDENCIAS_E_EXECUCAO.md). Os arquivos citados acima ficam em docs/evidencias/. Resultados de testes locais, HTTP, navegador e inferência são distintos; não foram intercambiados como evidência.

## Versionamento, decisões e continuidade

Checkpoint: e0f1125. Branch: main (checkpoint inicial). Enviado ao repositório privado https://github.com/rychardssilva/projeto-sistemas-distribuidos, com integração linear na main. As correções e evidências finais aparecem em commits posteriores aos checkpoints; o checkpoint sozinho não comprova todos os testes posteriores.

Decisões: [001-arquitetura.md](../decisions/001-arquitetura.md); fontes e licenças: [FONTES.md](../FONTES.md). Guia atualizado na consolidação. Não houve pausa de aprovação entre sprints; documentação individual foi consolidada ao final da execução.

Pendências / ponto de retomada: Não confundir prova com precisão de modelo: a foto CC0 não gerou detecções. Versões e recursos observados, sem mínimo de hardware inventado.

