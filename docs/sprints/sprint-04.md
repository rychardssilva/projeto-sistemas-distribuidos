# Sprint 4 — Análise YOLO e Tesseract

Estado: **bloqueada**. Registro consolidado em 14/11/2026 a partir dos arquivos, histórico e evidências reais.

## Etapas e implementação

4.1 fixtures e foto CC0 documentadas; 4.2 fila e lease; 4.3 YOLO11n CPU; 4.4 OCR integral e conferência; 4.5 resultados e recuperação.

Arquivos: services/analysis/; scripts/prepare_model.py; datasets/demo/; scripts/evaluate.py.

Cada tarefa individual está transcrita e classificada em [MATRIZ_TAREFAS.md](../MATRIZ_TAREFAS.md). O plano original foi preservado. “Em andamento” indica aceitação parcial, não ausência de implementação.

## Validação

evaluation.json: 12/12 fixtures; real-photo.json: inferência real com falso negativo; recovery.json: SIGKILL, retomada e escritor antigo bloqueado.

Comandos reproduzíveis em [TESTES.md](../TESTES.md) e [DEPENDENCIAS_E_EXECUCAO.md](../DEPENDENCIAS_E_EXECUCAO.md). Os arquivos citados acima ficam em docs/evidencias/. Resultados de testes locais, HTTP, navegador e inferência são distintos; não foram intercambiados como evidência.

## Versionamento, decisões e continuidade

Checkpoint: ed0cb73. Branch: sprint/04-analise. Enviado ao repositório privado https://github.com/rychardssilva/projeto-sistemas-distribuidos, com integração linear na main. As correções e evidências finais aparecem em commits posteriores aos checkpoints; o checkpoint sozinho não comprova todos os testes posteriores.

Decisões: [001-arquitetura.md](../decisions/001-arquitetura.md); fontes e licenças: [FONTES.md](../FONTES.md). Guia atualizado na consolidação. Não houve pausa de aprovação entre sprints; documentação individual foi consolidada ao final da execução.

Pendências / ponto de retomada: Bloqueio da aceitação fotográfica: faltam 12 fotos físicas com etiquetas e expectativas. Não bloqueia uso do sistema. Mudança de versão e queda de media durante inferência foram posteriormente validadas em pipeline-lifecycle.json.

