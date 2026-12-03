# Alertas ambientais

Abra **Alertas** no menu do site. Operadores configuram o local, a grandeza (temperatura em °C, umidade em % ou pressão em hPa), a origem real/simulada e pelo menos um limite. Leitores consultam regras e ocorrências, sem escrever. Os limites são escolhas do grupo e não um diagnóstico de plantas.

Duas leituras consecutivas, em instantes distintos, do mesmo sensor, local e origem precisam estar acima do máximo ou abaixo do mínimo. Valores iguais ao limite são normais. Repetir uma leitura não conta como confirmação. Existe apenas um alerta ativo por regra e sensor; duas leituras normais o normalizam. Duas leituras na condição oposta encerram o alerta anterior e abrem a nova condição. A confirmação conta leituras, não uma duração fixa.

Marcar **Ciente** registra operador e horário, sem resolver a condição. Editar uma regra encerra seus alertas ativos anteriores por mudança de configuração; criar outra regra preserva as existentes. Dados simulados já gerados são reavaliados; regras reais consideram as novas leituras. Salvar valores iguais ao editar não reinicia a regra. O limite vigente na abertura fica preservado no histórico.

O serviço Docker `alerts-worker` verifica a cada rodada de aproximadamente 30 segundos, sem depender de página aberta. Para regras simuladas, consulta o histórico existente, inclusive anterior à regra; para regras reais, usa as últimas 24 horas e apenas leituras posteriores à criação/alteração. Horários futuros são ignorados nos dois casos. A decisão considera as duas leituras elegíveis mais recentes por sensor, não qualquer pico antigo. Reais e simulados não se confirmam entre si. O histórico e os limites ficam no SQLite de controles de medições, no volume persistente `measurements`; as séries permanecem no InfluxDB. O backup pausa o novo worker junto dos demais escritores.

A página mostra todos os alertas ativos e até 100 ocorrências encerradas recentes, com horário/erro da última verificação. A Visão geral apresenta os ativos independentemente de seus filtros. Não há envio de e-mail/WhatsApp nem alertas de ausência de sensor nesta versão.

## APIs

- `GET /api/medicoes/alerts`: regras, ocorrências recentes, total ativo e estado da verificação; exige `measurements:read`.
- `POST /api/medicoes/alerts/rules`: `site_id`, `field` (`temperature_c`, `humidity_pct`, `pressure_hpa`), `source` (`real`, `simulated`), `minimum` e `maximum` (número ou `null`). Exige usuário humano com `measurements:write`; valores respeitam a faixa do sensor e mínimo deve ser menor que máximo.
- `POST /api/medicoes/alerts/{id}/acknowledge`: registra ciência; exige a mesma permissão de escrita humana. Campos de autoria/data não vêm do cliente.

Nenhum limite real é criado automaticamente. Para testar, configure uma regra de origem simulada e envie duas novas leituras com horário atual e o mesmo local/sensor. Você também pode configurar os limites depois de gerar a simulação: duas leituras antigas elegíveis fora do mesmo limite podem disparar o alerta. O ensaio automatizado de integração usa bucket e catálogo temporários para não deixar regras ou alertas de teste no sistema.

Para gerar leituras atuais sem enviar JSON manualmente, siga os comandos `--demo --scenario high`, `low` e `recovery` no [roteiro da apresentação](../PASSO_A_PASSO.md). Encerre o cenário anterior antes de iniciar outro para o mesmo local.

## Exclusão pelo operador

- **Excluir alerta** remove a ocorrência da tela e da contagem, mantendo os limites. O estado interno evita recriar a mesma ocorrência na próxima verificação. Uma nova condição confirmada após normalização pode gerar outro alerta.
- **Excluir limites e alertas** remove a regra e suas ocorrências, interrompendo esse monitoramento. Não exclui medições ou fotos.
- Ambas exigem confirmação e permissão de operador; leitores apenas consultam.

## Visão geral e quantidade

Os alertas ativos aparecem também na Visão geral, para operadores e leitores. Cada cartão informa a quantidade de leituras consecutivas do mesmo sensor fora do mesmo limite na sequência mais recente avaliada. Repetir a verificação não aumenta esse número; horários repetidos contam uma vez. Não é a soma de todos os picos históricos. A contagem do histórico anterior à atualização fica sem número quando não puder ser reconstruída.

## Regras independentes

Um novo cadastro cria uma regra independente, mesmo para o mesmo local, grandeza e origem. O botão Editar limites envia o identificador da regra e modifica apenas ela. A lista mostra todas as regras e sua quantidade. Regras existentes são preservadas na migração; configurações substituídas antes desta atualização precisam ser cadastradas novamente.

### Limpeza das leituras e alertas

O comando `python scripts/clear_measurements.py` encerra os alertas ativos de simulação com o motivo **Leituras removidas**. Preserva as regras, os valores salvos no histórico, as fotos e as leituras reais. Esse encerramento não significa normalização. O verificador de alertas é pausado durante a limpeza e retomado se estava funcionando; novas leituras podem abrir novas ocorrências.

### Apagar somente o modo de demonstração

Encerre os simuladores e execute em uma única linha:

```powershell
.venv\Scripts\python.exe scripts/clear_measurements.py --demo-only
```

Confirme digitando **LIMPAR**. Remove leituras do modo `--demo` de todos os dias e locais, incluindo seus cenários `high`, `low` e `recovery`. Preserva os cenários semanais, `--start`, `--time-test`, fotos, regras e leituras reais. Encerra somente os alertas ativos dos sensores demo removidos. As leituras preservadas continuam sendo simuladas e servem de evidência do funcionamento da associação.
