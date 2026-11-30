# Conectar o sensor na apresentação

O banco das leituras é **nosso InfluxDB 2 OSS**. Não é obrigatório existir banco na VPS. Vamos escolher o transporte conforme o que o professor fornecer.

| O que ele fornece | Caminho | Modo |
|---|---|---|
| Programa que envia JSON por HTTP | VPS → entrada HTTP → nosso InfluxDB | `http` |
| Broker e tópico MQTT | Sensor → broker → nosso assinante → nosso InfluxDB | `mqtt` |
| Saída compatível com InfluxDB 2 / line protocol | VPS → bucket de entrada do nosso InfluxDB → normalização local → leituras do site | `influx-write` |
| InfluxDB já existente com dados | Banco remoto → coletor → nosso InfluxDB | `influx-pull`, alternativa |

Os modos são alternativas. Escolha um para evitar tratar o mesmo sensor como duas fontes. Não é necessário receber dados por todos ao mesmo tempo.

## Escolher entre as duas direções na apresentação

**Versão A — a VPS envia:** se ela envia JSON, execute `python -m scripts.configure_sensor --mode http`. Se escreve usando o Client do InfluxDB, execute `python -m scripts.configure_sensor --mode influx-write`. Siga as seções abaixo para iniciar a entrada e disponibilizar um endereço de rede ou túnel. A credencial é nossa, de recebimento/escrita, e o local padrão deve ser o mesmo escolhido para as fotos.

**Versão B — nosso programa busca:** se o IP disponibiliza InfluxDB 2 para leitura, execute `python -m scripts.configure_vps --prepare-only`. O assistente pede endereço, organização, bucket, measurement, campos, unidade da pressão, local/sensor padrão e token de leitura remoto. Confira com `python -m scripts.presentation_check`; depois ative com `python -m scripts.configure_vps --activate` e mantenha `sensor-collector` iniciado. A preparação não inventa leituras nem modifica o banco remoto.

Configurar HTTP/MQTT desativa a consulta remota; ativar a consulta remota pausa HTTP/MQTT; escrita direta faz o coletor consultar apenas nosso bucket de entrada. Não mantenha publicadores enviando para uma entrada antiga depois de trocar o modo: encerre o publicador/túnel e desligue `sensor-entry` quando não precisar receber escritas. As leituras já guardadas são preservadas.

Em ambos os caminhos, rode `python -m scripts.presentation_check` e confira a primeira leitura. “PENDENTE” significa que ainda não há dado suficiente para validar; não é sucesso de ponta a ponta. Não execute os assistentes com endereços ou tokens inventados para apenas testar o menu.

## Como interpretar Client, HTTP e IP acessível

Client do InfluxDB é uma biblioteca; não informa sozinho a direção da conexão. Pode ser usado pelo programa da VPS para escrever no nosso InfluxDB ou por um programa para consultar um banco remoto. HTTP também pode significar nossa API JSON, a API de escrita InfluxDB ou a API de consulta Flux. Um IP acessível não garante que o caminho inverso, da VPS para nosso computador, esteja aberto.

| Situação confirmada na hora | Modo e credencial |
|---|---|
| A VPS usa o Client ou HTTP para escrever no **nosso InfluxDB** | `influx-write`: fornecemos URL acessível, organização, bucket de entrada e token nosso somente de escrita. |
| A VPS envia JSON para **nossa API** | `http`: fornecemos URL `/sensor/readings` e nossa chave técnica Bearer. |
| O IP expõe um **InfluxDB remoto para consulta** | `influx-pull`: recebemos URL, organização, bucket e token remoto somente de leitura. |
| O IP expõe um **broker MQTT** | `mqtt`: recebemos host, porta, tópico e credenciais de assinatura. |

Todos os modos terminam no nosso bucket `leituras`. Não entregue o token administrativo do nosso banco. Para o Client escrever, configure o Write API do InfluxDB 2 com URL base da entrada (porta 8088 ou túnel), organização, bucket e token fornecidos; a entrada encaminha `POST /api/v2/write`. Não oferece APIs administrativas nem consultas. O Client pode usar escrita em lote; confirme o flush/close do escritor para não deixar dados apenas na memória do publicador.

Se for uma API HTTP remota que apenas devolve JSON, não confunda com envio JSON à nossa API: será necessário conhecer o endpoint, autenticação e formato antes de preparar um coletor específico. Não presumimos compatibilidade com qualquer API desconhecida.

## Preparar antes

Com a instalação normal preparada e o Docker aberto:

```powershell
.venv\Scripts\python.exe -m pip install -r requirements-base.lock
docker compose build measurements
docker compose up -d measurements web
```

`paho-mqtt` é a biblioteca Python usada para MQTT. O sensor tem credencial técnica própria; as contas de leitor/operador e o OAuth do site continuam funcionando como antes. A chave técnica permite somente receber leituras, sem acesso a fotos, usuários ou consultas.

## HTTP: o professor consegue fazer um POST

```powershell
.venv\Scripts\python.exe -m scripts.configure_sensor --mode http
docker compose --profile sensor up -d sensor-input mqtt-sensor sensor-entry
```

O assistente pergunta os nomes dos campos, a unidade da pressão e o campo/formato do horário. No padrão, a requisição é:

```http
POST /sensor/readings
Authorization: Bearer <conteúdo de .local/sensor-token>
Content-Type: application/json
```

```json
{
  "timestamp": "2026-11-29T15:00:00Z",
  "temperature": 25.5,
  "humidity": 60,
  "pressure": 101325
}
```

O horário acima é apenas exemplo: use o horário real da medição. Também são aceitos `site_id`, `sensor_id` e `rssi`. Sem local/sensor, são usados os padrões escolhidos no assistente. `site_map`, `site_field`, `sensor_field` e `rssi_field` podem ser ajustados em `.local/sensor.json` se os nomes forem diferentes.

Aceita um objeto ou uma lista de até 100 objetos; limite de 256 KiB. JSON deve conter as três grandezas no mesmo registro. Dados aninhados, textos com números/unidades e mensagens binárias precisam de um adaptador específico depois de vermos o formato; o programa não adivinha.

O formato de horário pode ser `iso` com deslocamento explícito, segundos Unix (`s`) ou milissegundos Unix (`ms`). O horário de chegada não substitui o horário da medição. Pressão pode ser Pa ou hPa, configurada explicitamente. Uma mensagem inválida é recusada. O mesmo sensor/origem/instante identifica o mesmo ponto: reenvios não acrescentam linhas duplicadas; valores corrigidos atualizam aquele ponto. Se houver vários sensores, eles precisam enviar identificadores diferentes.

Resposta 200 confirma persistência; 401 indica credencial recusada, 400 dados incompatíveis, 413 excesso de tamanho e 503 entrada desativada ou armazenamento indisponível. Se houver falha parcial de armazenamento em um lote, reenvie o lote: a identidade estável permite retomar.

## MQTT: o professor fornece broker e tópico

```powershell
.venv\Scripts\python.exe -m scripts.configure_sensor --mode mqtt
docker compose --profile sensor up -d mqtt-sensor
docker compose logs --tail 30 mqtt-sensor
```

Informe host, porta, TLS, tópico, usuário e senha. A senha fica em `.local/mqtt-password`, fora do Git. O assinante faz conexão de saída; normalmente não exige abrir porta no seu PC. Não é criado um broker público nosso. O broker precisa estar acessível ao Docker e permitir assinatura do tópico fornecido.

O conteúdo da mensagem segue o mesmo JSON da entrada HTTP e o mesmo mapeamento de campos. TLS verifica certificados; para uma autoridade própria, salve o certificado em `.local` e configure `mqtt.ca_file` como `/config/nome-do-certificado.pem`. Não desative a verificação para contornar erro.

A assinatura usa QoS 1 e confirma mensagens após gravar. Peça ao publicador QoS 1; se ele usar QoS 0, não existe garantia de reentrega. A sessão usa um identificador estável até reconfigurar. O processo tenta reconectar após falhas. Mensagens inválidas são registradas como inválidas e descartadas para não bloquear a fila; falhas de armazenamento não são confirmadas. Isso não promete recuperar mensagens que o broker/publicador não guardou.

`aguardando_leituras` confirma assinatura aceita, não comprova que o sensor publicou. `assinatura_recusada`, `conexao_recusada` ou `falha` indicam conferir permissões, acesso e TLS. Os logs não imprimem senhas ou o conteúdo original das mensagens.

## Escrita direta no nosso InfluxDB

```powershell
.venv\Scripts\python.exe -m scripts.configure_sensor --mode influx-write
docker compose --profile sensor up -d sensor-input sensor-entry
docker compose up -d sensor-collector
```

O comando cria/reutiliza o bucket `entrada-sensor` e uma credencial **somente de escrita nesse bucket**. Os dados de conexão ficam em `.local/sensor-influx-access.json`. Nunca entregue o token administrativo do `.env`.

Configure a saída do sensor/Telegraf com:

- URL: endereço acessível da entrada, por exemplo `http://IP_DO_PC:8088` ou o túnel descrito abaixo.
- Organização, bucket e token: os valores do arquivo privado.
- API: `POST /api/v2/write?org=ORGANIZACAO&bucket=entrada-sensor&precision=s`, com `Authorization: Token TOKEN`.
- Measurement/campos e unidade: os que você informou no assistente.

Exemplo de line protocol, com timestamp Unix real em segundos no lugar do exemplo:

```text
measurements temperature=25.5,humidity=60.0,pressure=101325.0 1795953600
```

Se o publicador envia nanossegundos, configure `precision=ns`; a precisão da URL deve coincidir com o timestamp. As tags de local/sensor são opcionais. Se vierem locais diferentes, ajuste `site_map` em `.local/influx.json` para o coletor não misturá-los.

A API InfluxDB devolve 204 quando aceita a escrita. Depois disso, o coletor consulta o **nosso bucket de entrada** a cada rodada de 30 segundos e grava o formato normalizado no bucket `leituras`, também nosso. Isso mantém o site, os gráficos e a associação compatíveis mesmo quando os campos do sensor têm outros nomes. Não requer banco no servidor do professor.

A entrada publica apenas a rota de escrita do InfluxDB, sem interface administrativa, leitura ou criação de tokens. Caso o programa do professor exija outras APIs além da escrita, será necessário ajustar essa integração. O token restrito não pode consultar nem escrever no bucket final.

## Fazer a VPS alcançar seu computador

HTTP e escrita direta precisam de um caminho de rede de entrada. **Salvar configurações não cria esse caminho automaticamente.** MQTT com broker remoto é conexão de saída.

### Mesma rede, acesso direto

Descubra o IPv4 do seu computador com `ipconfig`. Exemplo: se for `192.168.1.10`, configure:

```powershell
.venv\Scripts\python.exe -m scripts.configure_sensor --mode http --bind-address 192.168.1.10
docker compose --profile sensor up -d sensor-input sensor-entry
```

Troque `http` por `influx-write` se esse for o transporte. O programa do professor deve alcançar `http://192.168.1.10:8088`. O IPv4 é exemplo, não copie sem conferir. Pode ser necessário permitir TCP 8088 no firewall do Windows, limitado à rede ou origem autorizada. A rede da faculdade pode bloquear comunicação entre dispositivos.

Essa entrada é separada do site em `127.0.0.1:8080`; não é preciso mudar callbacks OAuth. O exemplo HTTP sem TLS destina-se a rede controlada. Para atravessar a internet, use túnel SSH/VPN ou HTTPS; não publique token ou porta administrativa no roteador.

### VPS remota: túnel SSH reverso

Se o professor fornecer acesso SSH e autorizar encaminhamento de porta, deixe a entrada em localhost e abra outro terminal:

```powershell
ssh -N -o ExitOnForwardFailure=yes -o ServerAliveInterval=30 -R 127.0.0.1:18088:127.0.0.1:8088 USUARIO@ENDERECO_DA_VPS
```

O terminal precisa permanecer aberto. O programa executado **no host da VPS** poderá enviar para `http://127.0.0.1:18088/sensor/readings` ou `/api/v2/write`, conforme o modo. Verifique na VPS:

```sh
curl http://127.0.0.1:18088/health
```

Isso confere o caminho até a entrada. A autenticação e a persistência ainda precisam de uma leitura real. Encaminhamento depende de permissão do SSH e de a porta estar livre. Se o publicador estiver em outro contêiner/máquina, o `127.0.0.1` dele será diferente: o professor precisa definir como alcançar a porta encaminhada. Não presuma acesso a SSH, VPN ou mudanças de firewall sem que sejam fornecidos.

## Conferir a primeira leitura e a foto

Depois de escolher o modo e estabelecer o caminho:

```powershell
.venv\Scripts\python.exe -m scripts.presentation_check
```

Em HTTP/MQTT, o comando consulta nosso InfluxDB e considera apenas leituras do transporte selecionado, sem exigir token/banco do professor. Em escrita direta, confere o nosso bucket de entrada e a normalização. Sem primeira leitura, o resultado é **PENDENTE**, mesmo que o servidor responda.

Continue com o [roteiro de foto, relógio e análise](APRESENTACAO.md). Informe o horário atual do celular, use uma foto original com EXIF e escolha o mesmo local da leitura. A associação aceita até dez minutos antes/depois, inclusive. Nenhuma data é alterada para forçar correspondência.

Para pausar e encerrar a entrada depois:

```powershell
.venv\Scripts\python.exe -m scripts.configure_sensor --pause
docker compose stop sensor-entry sensor-input mqtt-sensor
```

Isso preserva leituras. A pausa interrompe HTTP/MQTT e normalização; desligar `sensor-entry` também fecha a porta de escrita direta. Encerre o túnel com Ctrl+C. Os tokens permanecem privados para reutilização; revogue o token InfluxDB se precisar retirar definitivamente o acesso de quem o recebeu.

## Se o formato na hora for diferente

Peça uma mensagem de exemplo sem segredo e confira: transporte, campos, unidade, horário, identificação do sensor e forma de acesso. A implementação cobre os formatos acima; não promete aceitar qualquer protocolo. Nada será apresentado como dado real se vier do simulador.

Referências: [cliente Eclipse Paho](https://eclipse.dev/paho/clients/python/docs/), [escrita na API InfluxDB 2](https://docs.influxdata.com/influxdb/v2/api/write/) e [tokens com permissões por bucket](https://docs.influxdata.com/influxdb/v2/api/authorizations-api-tokens/).
