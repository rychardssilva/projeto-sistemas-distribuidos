# Sprint 1 — OAuth e autorização

Estado: **concluída**. Registro consolidado em 14/11/2026 a partir dos arquivos, histórico e evidências reais.

## Etapas e implementação

1.1 identidades SQLite e seeds; 1.2 grants Authlib e PKCE S256; 1.3 cliente web e sessões; 1.4 escopos/recurso/proxy; 1.5 testes positivos e negativos.

Arquivos: services/auth/app.py; common/http.py; common/sessions.py; services/web/app.py; infra/nginx/default.conf.

Cada tarefa individual está transcrita e classificada em [MATRIZ_TAREFAS.md](../MATRIZ_TAREFAS.md). O plano original foi preservado. “Em andamento” indica aceitação parcial, não ausência de implementação.

## Validação

pytest.txt, smoke.json, failures.json: código/verifier/state inválidos, expiração/revogação, leitor/máquina limitados, auth indisponível 503.

Comandos reproduzíveis em [TESTES.md](../TESTES.md) e [DEPENDENCIAS_E_EXECUCAO.md](../DEPENDENCIAS_E_EXECUCAO.md). Os arquivos citados acima ficam em docs/evidencias/. Resultados de testes locais, HTTP, navegador e inferência são distintos; não foram intercambiados como evidência.

## Versionamento, decisões e continuidade

Checkpoint: b88eae8. Branch: sprint/01-autenticacao. Enviado ao repositório privado https://github.com/rychardssilva/projeto-sistemas-distribuidos, com integração linear na main. As correções e evidências finais aparecem em commits posteriores aos checkpoints; o checkpoint sozinho não comprova todos os testes posteriores.

Decisões: [001-arquitetura.md](../decisions/001-arquitetura.md); fontes e licenças: [FONTES.md](../FONTES.md). Guia atualizado na consolidação. Não houve pausa de aprovação entre sprints; documentação individual foi consolidada ao final da execução.

Pendências / ponto de retomada: Conclusão no HTTP local autorizado. HTTPS remoto não implantado/testado; acesso compartilhado por um grupo, sem OIDC ou segregação por organização.

