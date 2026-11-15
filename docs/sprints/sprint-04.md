# Sprint 4 — Análise YOLO e Tesseract

Estado: **em andamento (aceitação física parcial)**. Atualizado em 15/11/2026: 12 fotos autorizadas e 4 adaptações por IA reunidas, anotadas e processadas. A falta de material autorizado para ensaio foi resolvida; validação de etiquetas físicas e ensaio humano continuam pendentes. Registro original consolidado em 14/11/2026 preservado abaixo.

## Etapas e implementação

4.1 fixtures e foto CC0 documentadas; 4.2 fila e lease; 4.3 YOLO11n CPU; 4.4 OCR integral e conferência; 4.5 resultados e recuperação.

Arquivos: services/analysis/; scripts/prepare_model.py; datasets/demo/; scripts/evaluate.py.

Cada tarefa individual está transcrita e classificada em [MATRIZ_TAREFAS.md](../MATRIZ_TAREFAS.md). O plano original foi preservado. “Em andamento” indica aceitação parcial, não ausência de implementação.

## Validação

Nova evidência: AVALIACAO_FOTOGRAFICA.md, photo-evaluation.json e photo-thresholds.json. 16/16 execuções técnicas, 3/4 estados nas montagens, 5/7 positivos e 4/4 negativos nas fotos originais anotadas; erro OCR e falsos negativos preservados. Quatro limiares comparados; mantido 0,25. Fontes, licenças, prompts e hashes em datasets/photos. Origem editada exibida na interface.

evaluation.json: 12/12 fixtures; real-photo.json: inferência real com falso negativo; recovery.json: SIGKILL, retomada e escritor antigo bloqueado.

Comandos reproduzíveis em [TESTES.md](../TESTES.md) e [DEPENDENCIAS_E_EXECUCAO.md](../DEPENDENCIAS_E_EXECUCAO.md). Os arquivos citados acima ficam em docs/evidencias/. Resultados de testes locais, HTTP, navegador e inferência são distintos; não foram intercambiados como evidência.

## Versionamento, decisões e continuidade

Checkpoint: ed0cb73. Branch: sprint/04-analise. Enviado ao repositório privado https://github.com/rychardssilva/projeto-sistemas-distribuidos, com integração linear na main. As correções e evidências finais aparecem em commits posteriores aos checkpoints; o checkpoint sozinho não comprova todos os testes posteriores.

Decisões: [001-arquitetura.md](../decisions/001-arquitetura.md); fontes e licenças: [FONTES.md](../FONTES.md). Guia atualizado na consolidação. Não houve pausa de aprovação entre sprints; documentação individual foi consolidada ao final da execução.

Pendências / ponto de retomada: Bloqueio da aceitação fotográfica: faltam 12 fotos físicas com etiquetas e expectativas. Não bloqueia uso do sistema. Mudança de versão e queda de media durante inferência foram posteriormente validadas em pipeline-lifecycle.json.

