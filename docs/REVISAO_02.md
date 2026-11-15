# Segunda revisão técnica

14/11/2026, America/Sao_Paulo. Base: `28e17ad`. Nova rodada solicitada pelo usuário, preservando a implementação, os dados e as evidências da revisão anterior.

## Defeitos reproduzidos

- Um inteiro JSON com centenas de dígitos em temperatura/umidade provocava `OverflowError` na conversão implícita para float durante `math.isfinite`, retornando HTTP 500. Inteiros agora passam diretamente pela validação de intervalo; floats continuam sendo verificados contra NaN/infinito. Valores fora dos limites retornam 400.
- `offset` maior que o inteiro BSON suportado pelo MongoDB retornava HTTP 500 ao executar a consulta. O helper de paginação agora limita o valor ao intervalo 0–9223372036854775807, antes de acessar o banco. O contrato OpenAPI foi atualizado.

Os dois erros foram confirmados por requisição HTTP antes da correção. Não foram criados registros inválidos nesses ensaios.

Também foi corrigida uma falha no executor de avaliação: ele não retornava erro em caso de divergência dos resultados esperados e reutilizava IDs anteriores. Agora a revisão chama `evaluate --fresh`, criando tarefas novas, e a avaliação termina com código diferente de zero em caso de falha técnica ou divergência nas fixtures. `scripts/evaluation_failure_test.py` verifica o caminho negativo com inferência real e uma expectativa deliberadamente incorreta, em manifesto temporário separado; não altera o dataset oficial.

## Testes e rastreabilidade

Comando da rodada:

```powershell
.venv\Scripts\python -X utf8 -m scripts.review_suite --output docs/evidencias/revisao-02
```

As dez suítes verificam testes locais, fluxo OAuth/API, entradas inválidas, inferência real nas fixtures, navegador, falhas de serviços, recuperação de lease, versões do pipeline, S3/time series e interface durante indisponibilidade. Resultados, durações e horário UTC por suíte ficam em `evidencias/revisao-02/summary.json`; os logs ficam ao lado. O diretório da primeira revisão permanece preservado.

Foram acrescentados casos para inteiros enormes de ambos os sinais e ambos os campos numéricos; offsets enormes nas três APIs; PKCE plain recusado; tentativa de ampliar escopos do simulador; restrição dos clientes de introspecção; credencial de introspecção incorreta; e impedimento de revogar token pertencente a outro cliente.

O teste novo de escopos inicialmente presumiu resposta 400 e depois presumiu campo `scope` vazio presente. Essas duas expectativas foram corrigidas ao observar a implementação: Authlib emite token sem o campo quando a interseção é vazia. A asserção relevante verifica que o token não ganha escopos nem recursos na introspecção; não se alterou o servidor para satisfazer uma expectativa incorreta de teste.

## Resultados e restauração

Resultado da bateria: **25 testes locais, 19 verificações smoke, 42 casos de API, 12/12 fixtures em tarefas novas, 10 falhas/reinícios, 5 recuperações, 5 verificações do pipeline e 4 da interface**, aprovados. Edge desktop/móvel e verificações internas de S3/time series também aprovados. O controle negativo da avaliação executou inferência real com sucesso e retornou erro 1, como esperado para o manifesto deliberadamente divergente; isso comprova o caminho de falha do executor, não uma falha de inferência.

Backup/restauração repetidos com sucesso: snapshot `backups/20261115T014311Z`, restaurado em volumes novos do projeto `sd-restore-review-aada3a7b`. Coincidiram 135 leituras, 135 controles de ingestão, 2 vasos, 48 metadados de fotos e 48 tarefas; os 45 objetos S3 tiveram hashes conferidos. Evidência: `evidencias/revisao-02/backup-restore.json` e logs ao lado. Contagens incluem testes adicionais, não apenas as 120 leituras do simulador. O projeto de restauração foi parado e o original retomado, preservando ambos os conjuntos de volumes.

Reprodução do teste: `.venv\Scripts\python -X utf8 -m scripts.backup_roundtrip_test`. Ele interrompe temporariamente os serviços deste projeto para backup consistente e liberação de RAM; cria novo projeto a cada execução e retoma o original no final.

Clone offline não foi repetido nesta rodada; a evidência anterior permanece histórica, sem atribuí-la ao commit atual. Nenhum arquivo, histórico ou volume anterior foi apagado.

## Pendências de aceitação

Continuam pendentes as 12 fotos físicas com etiquetas, sua avaliação/calibração e a revisão/ensaio humano do grupo. Fixtures sintéticas não substituem fotografias. Não há cache geral de todas as telas durante quedas; o detalhe preserva as seções disponíveis. Permanecem os limites operacionais descritos no relatório final, incluindo host único, imagens/pesos previamente preparados e quatro avisos de depreciação Authlib também nesta rodada. Nenhuma tag de aceitação integral foi criada.
