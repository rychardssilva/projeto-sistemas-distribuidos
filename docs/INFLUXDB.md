# Leituras do sensor e InfluxDB 2 OSS

Atualizado em 30/11/2026. O banco das leituras é nosso InfluxDB. A informação recebida menciona Client do InfluxDB, HTTP e um IP acessível; isso ainda não define quem envia, quem consulta ou se haverá banco remoto. Mantemos os quatro modos preparados e escolhemos o transporte quando o responsável confirmar a conexão.

Se a VPS envia as leituras, usamos entrada HTTP, MQTT ou escrita direta no nosso bucket. Se ela disponibiliza um InfluxDB com dados, o coletor pode consultá-lo e armazenar no nosso banco. Client é uma biblioteca que também se comunica por HTTP: pode tanto ler quanto escrever, conforme a operação. Veja a seleção de modo no [roteiro de conexão do sensor](CONEXAO_SENSOR.md). Não é obrigatório obter token de leitura externo quando a VPS escreve no nosso sistema.

A foto da tela confirma bucket `horticultura`, measurement `measurements` e campos `temperature`, `humidity`, `pressure` e `rssi`. Ela não confirma unidades nem credenciais. A pressão em Pa segue a configuração preparada a partir das informações anteriores e precisa ser conferida com a primeira leitura real. Nenhuma tag apareceu naquele período; a ausência de local e sensor é suportada pelos valores padrão, sem adivinhar a origem dos dados.

## Como funciona

```mermaid
flowchart LR
  Sensor[Sensor e VPS do professor] -->|JSON HTTP| Entrada[Entrada autenticada]
  Sensor -->|MQTT| Assinante[Assinante MQTT]
  Sensor -->|line protocol| Bucket[Bucket local de entrada]
  Entrada --> Local[Nosso InfluxDB 2 OSS]
  Assinante --> Local
  Bucket --> Coletor[Normalização a cada 30 segundos]
  Coletor --> Local
  Remoto[InfluxDB remoto: se disponibilizado] -->|consulta somente de leitura| Coletor
  Simulador -->|API autenticada| Local
  Local --> API[API de medições]
  API --> Tela[Gráficos e associação com fotos]
```

O coletor consulta a VPS; não configura nem escreve no sensor ou no banco do professor. O InfluxDB local roda no serviço `influxdb`, versão fixada em 2.7.12, organização `observatorio` e bucket `leituras`. Os dados persistem em volumes Docker. Não há porta do banco publicada na rede.

O banco remoto inicialmente usa bucket `horticultura`, measurement `measurements`, campos `temperature` (°C), `humidity` (%), `pressure` (Pa) e `rssi` opcional. Pressão é convertida para hPa uma única vez na coleta. O horário original é preservado, com precisão local de microssegundos. Leituras reais têm origem `influxdb`; dados de teste têm origem `simulated` ou `simulated_scenario`.

MongoDB continua com fotos, trabalhos, resultados e Drive. SQLite mantém autenticação, sessões e, em um volume próprio de medições, o catálogo de locais e o controle técnico de idempotência. As séries de temperatura, umidade e pressão ficam no InfluxDB.

## Preparar a instalação

```powershell
python scripts/configure.py
docker compose build
docker compose up -d
python scripts/bootstrap.py
```

Em uma instalação nova, prepare o modelo como descrito no LEIA-ME antes de iniciar o worker. O configure gera credenciais locais sem substituir as existentes. Não troque o token local ou a senha sobre volumes já inicializados. `MEASUREMENTS_SOURCE` não seleciona mais o banco: as APIs sempre consultam o InfluxDB local.

A migração antiga só é executada explicitamente com `python scripts/bootstrap.py --migrate-legacy`, preservando nomes e IDs. O bootstrap normal não consulta as medições antigas do MongoDB. Os originais ficam intactos no MongoDB como histórico da migração, mas não são mais consultados pela API de medições. A marca de conclusão impede que repetir o bootstrap recrie simulações já apagadas ou desfaça renomeações posteriores. Leituras antigas sem pressão continuam sem pressão; nenhum valor é inventado.

## Na apresentação

O [roteiro de apresentação](APRESENTACAO.md) reúne preparação sem ativação, diagnóstico de acesso/campos, conferência de relógios/EXIF e envio de uma foto para validar a associação e a análise. Use `python -m scripts.configure_vps --prepare-only` para salvar primeiro, `python -m scripts.presentation_check` para conferir e `python -m scripts.configure_vps --activate` para ativar os dados reais.

Com os serviços já preparados, execute na pasta do projeto:

```powershell
python -m scripts.configure_vps
```

Informe endereço da VPS, organização, bucket e measurement. O token solicitado deve permitir somente leitura e não aparece enquanto é digitado. Ele fica no arquivo privado `.local/influx-token`, ignorado pelo Git. O programa grava `.local/influx.json`; o coletor recarrega a configuração a cada rodada, sem reconstruir imagens.

Ao ativar a conexão, a visualização muda para **somente leituras reais**, evitando associar a foto da apresentação a uma simulação. Os dados simulados continuam armazenados. Em até 30 segundos começa uma tentativa de coleta; a conclusão depende da rede e da quantidade de dados.

Confira:

```powershell
docker compose logs --tail 20 sensor-collector
docker compose exec -T measurements python -c "from pathlib import Path; print(Path('/data/collector-status.json').read_text())"
```

O estado mostra espera, conexão ou falha e o horário da tentativa. Não confunda processo saudável com conexão confirmada à VPS. Para conferir o mapeamento e obter uma mensagem de erro mais específica, execute `docker compose run --rm influx-query`; esse comando só consulta o banco remoto.

## Quando não existir local ou identificação do sensor

Não é obrigatório que o sensor forneça esses campos. A configuração padrão usa `default_site: demonstracao` e `default_sensor: sensor-demonstracao` quando as respectivas tags estiverem ausentes. No envio da foto, selecione **Local da demonstração**.

Se houver tags, ajuste em `.local/influx.json`:

```json
{
  "tags": {"site": "site_id", "sensor": "sensor_id"},
  "site_map": {"identificador-na-vps": "campo-01"},
  "default_site": "demonstracao",
  "default_sensor": "sensor-demonstracao"
}
```

Esse trecho é parte do arquivo completo; não substitua todo o arquivo por ele. Locais mapeados são cadastrados automaticamente sem sobrescrever nomes existentes. Identificadores externos presentes mas desconhecidos exigem mapeamento, para não misturar locais diferentes. Sensores identificados são mantidos separados. Se vários sensores não tiverem identificação alguma, o sistema não consegue distingui-los.

## Retomada, duplicação e fotos

O coletor salva um cursor somente depois de gravar todas as leituras de cada intervalo. Consulta intervalos de uma hora e revisita a última hora para recuperar leituras atrasadas ou campos que chegaram separados. Uma identidade estável por origem, instante, local e sensor impede duplicação quando o mesmo ponto é recebido novamente. Falha na rede não apaga os dados locais nem os substitui por simulação.

Reconsultar uma leitura sem alterações não a regrava nem muda seu primeiro horário de recebimento. Se o mapeamento mudar o local de uma leitura já coletada, o programa confirma a escrita no novo local antes de remover a cópia antiga. Uma interrupção nessa etapa pode ser retomada sem perder a leitura ou criar uma duplicação permanente. O estado `coletando` é atualizado durante buscas longas para distinguir trabalho em andamento de processo parado.

A primeira conexão procura as últimas 24 horas. `lookback_hours` aceita de 1 a 720; alterá-lo reinicia a busca inicial dessa configuração. Atrasos maiores que a sobreposição de uma hora exigem essa busca retroativa. Leituras ainda incompletas são revisitadas nas rodadas seguintes; campos ambientais inválidos fazem a rodada falhar, sem avançar sobre aquele intervalo. `rssi` é preservado se existir, mas não é obrigatório nem aparece como um quarto gráfico.

A foto usa a data EXIF, e a associação procura o mesmo local em até 600 segundos antes ou depois. A associação é recalculada a cada consulta. Se a foto chegar primeiro, a página sem associação atualiza automaticamente em 30 segundos; a leitura poderá aparecer depois. Os relógios e a interpretação do horário do celular e do sensor precisam estar coerentes. A chegada ao Drive não substitui o instante da captura.

## Simulação e limpeza

```powershell
docker compose run --rm simulator
python scripts/clear_measurements.py
```

O primeiro acrescenta dez leituras aleatórias no InfluxDB pela API autenticada. O segundo pede `LIMPAR` e apaga **somente leituras simuladas**, preservando as reais, usuários, locais, fotos e análises. Encerre simuladores antes da limpeza.

Para pausar a coleta e voltar a visualizar dados reais e simulados:

```powershell
python -m scripts.configure_vps --pause
```

Em `.local/influx.json`, `view` pode ser `real`, `simulated` ou `all`. Essa seleção afeta consultas, gráficos e associação; não apaga dados. Para retomar, execute novamente a configuração da VPS. Para consultar o armazenamento pelo terminal Docker: `docker compose exec -T measurements python -c "from services.measurements.store import InfluxStore; print(InfluxStore().readings())"`.

## Teste sem a VPS

`scripts/check_sensor_collection.py` testa o protocolo contra um bucket temporário no InfluxDB real. Não substitui a configuração da apresentação e remove seus pontos de teste. No PowerShell:

```powershell
Get-Content scripts/check_sensor_collection.py -Raw -Encoding utf8 | docker compose exec -T measurements python -
```

A conexão final continua dependendo do endereço, organização, credencial e estrutura efetiva fornecidos pelo professor. Os testes locais não comprovam acesso à VPS.

Referências: [instalação oficial com Docker](https://docs.influxdata.com/influxdb/v2/install/use-docker-compose/), [escrita HTTP](https://docs.influxdata.com/influxdb/v2/get-started/write/), [exclusão por predicado](https://docs.influxdata.com/influxdb/v2/write-data/delete-data/).
