# Revisão adicional solicitada pelo usuário

Revisão de 14/11/2026 (America/Sao_Paulo), partindo do commit `63b9adf`. Plano, pedido original, matriz das 292 tarefas, APIs, autenticação, mídia, worker, interface e procedimentos de recuperação foram confrontados com código e evidências. O resultado continua sendo um sistema funcional com aceitação parcial, não cumprimento integral do plano.

## Problemas reproduzidos e correções

1. Um objeto JSON como `vase_id` era interpretado como filtro MongoDB e aceito na ingestão. A API agora exige string antes de consultar o cadastro. O ensaio anterior à correção criou uma leitura sintética identificada por `sensor_id=review`, com metadado inválido; ela foi preservada como evidência, sem apagar dados ou incluí-la nas 120 leituras do simulador.
2. `image_id` numérico em tarefas causava HTTP 500. A API agora valida objeto JSON e UUID textual, retornando 400 para tipos inválidos e campos desconhecidos.
3. Datas extremas causavam estouro na conversão UTC ou na janela de correlação. Esses casos agora retornam 400 estruturado.
4. Um JPEG truncado passava por `Image.verify()` e falhava na decodificação posterior. O upload agora decodifica pixels antes de gravar o arquivo. Testes local e HTTP reproduzem a rejeição.
5. O upload não aplicava o limite de 128 caracteres de `capture_id` já previsto no contrato. A validação foi acrescentada.
6. No detalhe da foto, a queda de medições ou análise substituía toda a tela por erro. Agora a foto e as seções disponíveis permanecem, com avisos explícitos; histórico indisponível não é apresentado como histórico vazio. Erros 401/403 continuam bloqueando acesso.

## Reprodução e evidências

Resultado da rodada: todas as dez suítes executadas terminaram com código zero. Foram aprovados 20 testes locais, 19 verificações do fluxo HTTP, 35 casos de API, 12/12 conferências das fixtures sintéticas, 10 verificações de falhas/reinícios, 5 de recuperação, 5 do ciclo de vida do pipeline e 4 de indisponibilidade/retomada da interface. Também passaram a navegação desktop/móvel no Edge e as verificações internas de S3 privado, hashes, time series e ausência de duplicação das 120 leituras do simulador. Após as últimas alterações de mídia/interface, foram repetidos os testes locais, smoke, casos de API, navegador e falhas da interface.

Com o ambiente iniciado, executar:

```powershell
.venv\Scripts\python -X utf8 -m scripts.review_suite
```

O executor roda sequencialmente porque os testes de falha interrompem serviços do projeto. Salva resultado, duração e saída por suíte em `docs/evidencias/revisao/`. Para repetir apenas suítes afetadas, usar `--suites test_local smoke api_edges browser_test ui_failures`. Ele para e retorna erro se uma suíte falhar.

`summary.json` registra as execuções mais recentes selecionadas; os relatórios individuais de API, falhas, recuperação e pipeline permanecem em `docs/evidencias/`. A revisão não repete backup/restauração nem clone offline: suas evidências anteriores continuam identificadas como anteriores, e esses procedimentos não foram alterados.

## Limites mantidos

Faltam 12 fotografias físicas com etiquetas e avaliação/calibração correspondente, revisão acadêmica humana e ensaio do grupo. As 12 fixtures continuam declaradas sintéticas. A fotografia CC0 anterior apresentou falso negativo YOLO; esse resultado não foi ocultado nem substituído.

A proteção contra indisponibilidade da interface foi ampliada no detalhe, mas não há cache de páginas anteriores para todas as telas/dependências. A matriz foi corrigida para marcar esse requisito como parcial. Quatro avisos de depreciação da Authlib permanecem; não são erros de teste. Não foi criada tag de aceitação final.
