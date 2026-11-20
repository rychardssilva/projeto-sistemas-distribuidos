# Conexão opcional com o InfluxDB 2 do professor

O MongoDB continua sendo o banco do nosso sistema. A simulação atual também continua funcionando. O novo conector consulta um **InfluxDB 2 externo** e envia as leituras para a API de medições, que as guarda no MongoDB e permite associá-las às fotos.

```text
InfluxDB 2 do professor
   ↓ consulta Flux com token externo de leitura
Conector influx-import
   ↓ token OAuth do cliente collector
API de medições → MongoDB → interface e associação com fotos
```

Não há escrita, exclusão ou alteração no banco do professor. O conector faz `POST /api/v2/query`, que é uma operação de consulta. O token do InfluxDB é diferente dos tokens OAuth do nosso sistema e fica somente na configuração privada do conector.

## Informações que precisamos receber

- Endereço do InfluxDB 2, organização e bucket.
- Um token com permissão de **leitura** desse bucket.
- Nome da measurement, dos três campos e das tags de local e sensor.
- Unidade da pressão: `Pa` ou `hPa`.
- Valores usados para identificar os locais, para mapear às nossas estufas.

O bucket escolhido é **horticultura**. O exemplo usa measurement `measurements`, campos `temperature`, `humidity`, `pressure` e unidade `Pa`, conforme o planejamento recebido. Os valores de organização, endereço, tags e mapeamento dos locais continuam sendo **exemplos pendentes**. Ainda precisamos confirmar a estrutura real e o eventual uso de `rssi`. Não publique o token ou o arquivo preenchido no GitHub.

## Preparar

Com Docker aberto, na pasta do projeto:

```powershell
python scripts/configure.py
docker compose build measurements
docker compose up -d auth measurements
docker compose restart nginx
python scripts/bootstrap.py
Copy-Item infra/influx.example.json .local/influx.json
```

O configure adiciona a credencial do novo cliente `collector` sem trocar as credenciais antigas. O bootstrap cadastra esse cliente com permissão somente de escrita de medições. Não copie o exemplo sobre um arquivo InfluxDB já preenchido.

Edite `.local/influx.json` com os nomes verdadeiros. A seção `fields` mapeia nossos nomes para os nomes externos. `tags` identifica as colunas de local e sensor. `site_map` associa cada identificação externa a `estufa-01`, `estufa-02` ou `estufa-03`. Valores desconhecidos são recusados, sem inventar um local.

No `.env`, preencha `INFLUX_TOKEN` com o token externo. Se o InfluxDB estiver no Windows deste PC, o endereço visto pelo contêiner pode precisar ser `http://host.docker.internal:8086`; `localhost` dentro do contêiner é o próprio contêiner. Para o servidor do professor, use o endereço fornecido por ele.

## Consultar sem importar

```powershell
docker compose run --rm influx-import
```

O padrão consulta as últimas 24 horas e executa **dry-run**: lê, valida e informa a quantidade, sem gravar no MongoDB. Não é uma simulação de dados do professor: requer uma conexão verdadeira configurada.

Para escolher um período, use datas ISO com fuso somente neste comando técnico:

```powershell
docker compose run --rm influx-import python -m integrations.influxdb --dry-run --start 2026-11-19T00:00:00-03:00 --stop 2026-11-20T00:00:00-03:00
```

## Importar

```powershell
docker compose run --rm influx-import python -m integrations.influxdb
```

O comando informa quantas leituras foram criadas e quantas já existiam. `--start` e `--stop` também podem ser usados na importação. Repetir a consulta dos mesmos pontos não duplica os registros. O processo é executado por comando; não há sincronização automática contínua nem consulta direta do navegador ao InfluxDB.

Depois da importação, consulte as medições no site. A origem aparece como **InfluxDB**. O local mapeado e o instante original são preservados, permitindo a associação normal com as fotos, com tolerância padrão de um minuto.

## Validação e limites

Por decisão do grupo, a definição entre consulta direta e importação continua adiada. O funcionamento atual permanece como descrito acima: importação para MongoDB. A tolerância temporal também permanece em um minuto até decidir a regra para a cadência real de dez minutos. A simulação é somente para desenvolvimento; a avaliação final deverá usar os dados reais do professor.

- A conexão de consulta usa a API Flux do InfluxDB 2, não a API SQL do InfluxDB 3.
- Temperatura em °C e umidade em % são esperadas. A pressão em Pa é dividida por 100 uma única vez; em hPa é mantida.
- Os três campos precisam ter o mesmo instante, local e sensor. Campos ausentes ou com horários independentes são recusados. Quando conhecermos o esquema real, poderemos ajustar essa regra de agrupamento sem adivinhar valores.
- Não há conversão automática de outros formatos ou unidades. Valores não finitos e fora dos limites do projeto são recusados.
- O limite é de 50 mil leituras e 20 MiB por consulta; reduza o período quando necessário.
- A resposta é validada antes do envio das leituras. Se a importação falhar depois de começar a gravar, alguns pontos podem já ter sido importados; repita o período para completar com idempotência.
- Se um ponto externo já importado mudar de valor, o sistema informa conflito, pois as leituras locais são imutáveis.
- `python scripts/clear_measurements.py` remove **todas** as medições locais, incluindo as importadas. Não afeta o InfluxDB externo.
- A conexão com o banco real do professor só pode ser validada após recebermos o endereço, o acesso e o esquema correto. Testes locais de compatibilidade não comprovam acesso a esse servidor.

Referências oficiais: [consulta Flux pela API v2](https://docs.influxdata.com/influxdb/v2/query-data/execute-queries/influx-api/) e [conceitos de consulta do InfluxDB 2](https://docs.influxdata.com/influxdb/v2/get-started/query/).
