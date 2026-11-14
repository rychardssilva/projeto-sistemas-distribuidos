# Sprint 5 — Interface e integração

Estado: **em andamento**. Registro consolidado em 14/11/2026 a partir dos arquivos, histórico e evidências reais.

## Etapas e implementação

5.1 navegação/consultas; 5.2 upload e solicitação de análise; 5.3 detalhe completo; 5.4 permissões e falhas; 5.5 fluxo de ponta a ponta.

Arquivos: services/web/app.py; services/web/templates/; scripts/browser_test.py; scripts/smoke.py.

Cada tarefa individual está transcrita e classificada em [MATRIZ_TAREFAS.md](../MATRIZ_TAREFAS.md). O plano original foi preservado. “Em andamento” indica aceitação parcial, não ausência de implementação.

## Validação

smoke.json: 19 verificações; browser.txt e screenshots: Edge desktop e 390 px, login/painel/detalhe/medições.

Comandos reproduzíveis em [TESTES.md](../TESTES.md) e [DEPENDENCIAS_E_EXECUCAO.md](../DEPENDENCIAS_E_EXECUCAO.md). Os arquivos citados acima ficam em docs/evidencias/. Resultados de testes locais, HTTP, navegador e inferência são distintos; não foram intercambiados como evidência.

## Versionamento, decisões e continuidade

Checkpoint: 33bf63c. Branch: sprint/05-interface. Enviado ao repositório privado https://github.com/rychardssilva/projeto-sistemas-distribuidos, com integração linear na main. As correções e evidências finais aparecem em commits posteriores aos checkpoints; o checkpoint sozinho não comprova todos os testes posteriores.

Decisões: [001-arquitetura.md](../decisions/001-arquitetura.md); fontes e licenças: [FONTES.md](../FONTES.md). Guia atualizado na consolidação. Não houve pausa de aprovação entre sprints; documentação individual foi consolidada ao final da execução.

Pendências / ponto de retomada: Fluxo principal aprovado. Falta matriz exaustiva de todas as combinações de estados/versões e ensaio humano final. Gráfico opcional não implementado.

