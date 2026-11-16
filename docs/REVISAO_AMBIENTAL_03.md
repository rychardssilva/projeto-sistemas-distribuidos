# Terceira revisão geral

Rodada executada em 16/11/2026, com evidências em `evidencias/revisao-ambiental-03/`.

## Correção de compatibilidade

A busca temporal consultava somente `meta.site_id`. Medições antigas ainda estavam em `meta.vase_id`, de modo que uma foto anterior podia aparecer sem associação mesmo com uma leitura existente no horário. O problema foi reproduzido antes da correção.

Listagem e associação agora consultam também o campo antigo quando o novo campo está ausente. Quando `meta.site_id` existe, ele prevalece: um campo antigo divergente não associa a medição a outro local. Dados históricos não são reescritos e não recebem pressão inventada.

O teste real criou registros isolados de regressão e confirmou associação por horário, associação por identificador compartilhado e listagem sem misturar locais. Uma foto anterior à mudança de tema também foi aberta pela interface: a medição voltou a aparecer, com pressão indicada como não registrada. Evidências: `legacy.json` e `foto-anterior.json`.

## Outras correções

- A suíte informa a pasta da rodada aos testes. O teste do simulador salva seus arquivos nessa pasta, preservando evidências de revisões anteriores.
- O título do contrato OpenAPI foi atualizado para Observatório Ambiental.
- O teste de compatibilidade foi incluído na suíte geral para detectar regressões futuras.

## Verificações aprovadas

| Verificação | Resultado |
|---|---|
| Testes locais | 47 aprovados; seis avisos de depreciação da Authlib |
| API ambiental | Sete verificações aprovadas |
| Simulador | Intervalos distintos aceitos; repetição sem duplicação |
| Registros antigos | Associação por horário e captura, listagem e isolamento aprovados |
| Fluxo principal | 19 verificações aprovadas |
| API: entradas extremas e concorrência | 44 verificações aprovadas |
| Banco temporal, IDs e S3 privado | Aprovados |
| Falhas e reinícios | Dez verificações aprovadas |
| Recuperação de escrita e worker | Cinco verificações aprovadas |
| Versões do processamento e queda de mídia | Cinco verificações aprovadas |
| Telas durante indisponibilidade parcial | Quatro verificações aprovadas |
| Cadastro, login e visual móvel | Aprovados no navegador |
| Nova inferência sintética | 12/12 estados esperados de presença/ausência de texto |
| Código, templates, contrato e links locais | Verificados |
| Auditoria do conteúdo versionado | Sem segredos locais conhecidos ou artefatos proibidos |

O `summary.json` reúne as suítes executadas. A inferência sintética está em `evidencias/evaluation.json`; esses 12 estados não equivalem a precisão de transcrição nem a validação fotográfica de campo. Os registros de teste foram preservados e identificados para rastreabilidade.

## Estado final

Os nove serviços foram retomados; os componentes com healthcheck estão saudáveis. A revisão cobre os cenários executados e não garante ausência absoluta de defeitos. O BME280 continua simulado; a validação com hardware e as limitações de reconhecimento permanecem documentadas.
