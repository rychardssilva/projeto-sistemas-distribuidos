# Segunda revisão geral do projeto

Nova rodada executada em 16/11/2026. Evidências próprias em `evidencias/revisao-ambiental-02/`.

## Erro encontrado e correção

O simulador identificava capturas usando semente, local e horário. Ao executar a mesma semente e início com intervalos diferentes, os horários compartilhados podiam produzir valores distintos com a mesma chave, causando conflito HTTP 409.

A identificação agora inclui o intervalo para cadências diferentes da padrão. As chaves do cenário padrão de dez segundos foram preservadas. O intervalo é representado sem arredondamento na chave, para distinguir também valores próximos. Repetir um cenário continua idempotente.

O simulador também rejeita quantidade zero/negativa e intervalos zero, negativos, NaN ou infinitos antes de pedir token ou enviar dados.

## Verificações novas e repetidas

- 47 testes locais aprovados na rodada final, incluindo sete testes novos do simulador. Registro final: `evidencias/revisao-ambiental-02/local-final/test_local.txt`. A primeira rodada, anterior à inclusão dos testes novos, tinha 40.
- Simulador real executado com intervalos de 10, 20 e novamente 20 segundos: seis leituras novas, sem conflito e sem duplicação na repetição. Evidência em `simulador.json` e logs na pasta da revisão.
- Sete verificações ambientais e 44 casos de API aprovados, incluindo pressão, validações, limites temporais, paginação e concorrência.
- Fluxo de login, consulta, upload, armazenamento privado e inferência: 19 verificações aprovadas.
- Banco temporal, ausência de IDs duplicados e armazenamento privado verificados.
- Falhas de autenticação/armazenamento/reinício: dez verificações aprovadas.
- Recuperação de escrita e worker interrompido: cinco verificações aprovadas.
- Indisponibilidade de mídia e mudança de versão: cinco verificações aprovadas.
- Tela durante queda de medições/análises: quatro verificações aprovadas.
- Cadastro e login de leitor, apresentação ambiental e versão móvel verificados no Edge.
- Nova inferência das 12 fixtures sintéticas: 12 estados esperados de presença/ausência de texto coincidiram. Isso não mede precisão de transcrição nem desempenho em fotografias.
- Sintaxe Python, templates Jinja, contrato JSON e links locais conferidos. Auditoria sem segredos locais conhecidos ou artefatos proibidos no conteúdo preparado para o Git.

O `summary.json` da revisão reúne as suítes gerais; a rodada final local tem resumo próprio em `local-final/`. A inferência sintética está em `evidencias/evaluation.json`. Os registros criados para teste foram preservados.

## Estado final

Os nove serviços do projeto foram retomados. Os componentes com healthcheck estão saudáveis. Os cenários executados passaram; a revisão não garante ausência absoluta de defeitos. O BME280 continua simulado, e o reconhecimento visual mantém as limitações já documentadas.
