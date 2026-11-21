# Consulta direta ao InfluxDB 2

A API de medições consulta o InfluxDB 2 do professor por período, sem importar leituras para MongoDB. O acesso externo é somente de leitura. MongoDB continua guardando metadados das fotos, resultados e leituras simuladas de desenvolvimento.

```text
Navegador → Nginx → Web → API de medições → InfluxDB 2
                              ↓
                         Auth valida JWT
```

## Configuração

Execute `python scripts/configure.py`. O script cria `.local/influx.json` a partir de `infra/influx.example.json` somente se o arquivo não existir, preservando configurações anteriores.

Preencha esse JSON com endereço, organização, measurement, campos, tags e mapeamento dos locais/sensores reais. O bucket escolhido é `horticultura`, a measurement de referência é `measurements` e os campos são `temperature`, `humidity` e `pressure`. A pressão em Pa é convertida para hPa na resposta. O uso de `rssi` permanece pendente.

No `.env`, configure:

```dotenv
MEASUREMENTS_SOURCE=influxdb
INFLUX_TOKEN=TOKEN_DE_LEITURA_DO_PROFESSOR
MATCH_WINDOW_SECONDS=600
```

Não publique o token nem `.local/influx.json`. O token externo é diferente dos JWT dos usuários e deve ter somente leitura. Ainda faltam o acesso e a identificação real dos sensores. Para um InfluxDB no Windows do mesmo PC, pode ser necessário usar `http://host.docker.internal:8086`.

Atualize os serviços:

```powershell
docker compose build
docker compose up -d measurements media web
docker compose restart nginx
```

No site, use **Consultar período**. Cada requisição consulta o banco externo; não há importação, sincronização nem substituição por simulação em caso de falha. Sem configuração ou com falha externa, a API informa indisponibilidade. Sem período informado, considera as últimas 24 horas.

## Associação temporal

Seleciona a leitura mais próxima do mesmo local em até **dez minutos antes ou depois** da captura, incluindo os extremos. Em empate, prefere a leitura anterior; persistindo o empate, desempata pelo identificador. Fora da janela, não associa. Um identificador de captura compartilhado só tem prioridade dentro da janela.

Exemplo: foto às 14h07; leituras às 14h00 e 14h10. Seleciona 14h10, com diferença de três minutos. A interface mostra o horário e a diferença, sem afirmar simultaneidade.

O PDF define a cadência de dez minutos, mas não especifica o algoritmo de associação: esta é a regra adotada pelo projeto.

## Consulta técnica opcional

```powershell
docker compose run --rm influx-query
```

Consulta e valida as últimas 24 horas sem gravar dados. Para escolher um período:

```powershell
docker compose run --rm influx-query python -m integrations.influxdb --start 2026-11-19T00:00:00-03:00 --stop 2026-11-20T00:00:00-03:00
```

O comando Flux usa início inclusivo e fim exclusivo. A API adapta o fim para manter o contrato inclusivo dos filtros do projeto.

## Desenvolvimento e limites

Sem acesso externo, mantenha `MEASUREMENTS_SOURCE=simulated` no `.env` e recrie medições com `docker compose up -d measurements`. Nesse modo, o simulador e as consultas locais continuam funcionando. No modo `influxdb`, a ingestão pela API é bloqueada.

Não existe mais rotina de importação. Leituras antigas no MongoDB são preservadas, mas não são consultadas no modo InfluxDB. Limpar medições locais não altera o banco do professor nem os dados exibidos pela consulta direta.

Cada consulta aceita no máximo 50 mil leituras e 20 MiB; reduza o período quando necessário. Temperatura, umidade e pressão precisam compartilhar instante, local e sensor. Locais sem mapeamento ou leituras incompletas são recusados. A avaliação final exige validação com dados reais e fotos próprias com metadados.
