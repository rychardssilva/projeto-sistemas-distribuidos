# Preparar e conferir a apresentação

Este roteiro confere o acesso à VPS, a estrutura das leituras, os horários e uma foto original. O diagnóstico padrão só consulta. A opção `--upload` envia a foto para validar o fluxo completo pelo programa.

**Cenário atual: o InfluxDB é nosso.** Comece por [Conectar o sensor](CONEXAO_SENSOR.md) para escolher HTTP, MQTT ou escrita direta no nosso banco. As seções 1–3 abaixo são a alternativa para o caso de existir um InfluxDB remoto acessível; não são obrigatórias quando a VPS apenas envia leituras. Depois de configurar qualquer um dos modos, use as seções de relógio, foto e ensaio completo deste roteiro. O diagnóstico reconhece a entrada HTTP/MQTT automaticamente.

## Antes do dia

Prepare o projeto conforme o [LEIA-ME](../LEIA-ME.md), incluindo Docker, bootstrap e modelo YOLO. Deixe o sistema iniciado. Se esta atualização acabou de ser baixada, reconstrua a API de medições:

```powershell
docker compose build measurements
docker compose up -d --no-deps measurements
```

Os comandos deste guia usam o Python da `.venv` para evitar depender dos pacotes do Python global. Se esse ambiente ainda não existir:

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-base.lock
```

No Windows, o pacote de horários `tzdata` é instalado pelas dependências básicas. Não é preciso instalar InfluxDB, Tesseract ou YOLO no Windows: eles continuam no Docker.

Confirme as contas de operador e leitor antes de sair de casa. O ensaio automático de envio usa a conta inicial `operador` e as credenciais privadas da instalação. Ela deve continuar com perfil de operador.

## 1. Receber e salvar o acesso

Quando o professor fornecer o acesso:

```powershell
.venv\Scripts\python.exe -m scripts.configure_vps --prepare-only
```

O programa pede endereço HTTP/HTTPS da VPS, organização, bucket e measurement. Pressionar Enter mantém o valor mostrado. Os padrões são bucket `horticultura`, measurement `measurements`, campos `temperature`, `humidity`, `pressure` em Pa e `rssi` opcional.

O token solicitado deve permitir **leitura**. Ele não aparece na tela e fica em `.local/influx-token`, fora do Git. A configuração fica em `.local/influx.json`. `--prepare-only` salva sem ativar a coleta; ele não altera nem escreve no InfluxDB do professor.

Se a conexão passar por um túnel SSH aberto no Windows, o endereço dentro do Docker poderá precisar de `host.docker.internal` em vez de `127.0.0.1`. Se o professor fornecer IP/domínio acessível diretamente, use esse endereço. Confira essa condição no diagnóstico, sem presumir que localhost seja a VPS.

## 2. Conferir conexão e dados

```powershell
.venv\Scripts\python.exe -m scripts.presentation_check
```

Esse comando executa as consultas **de dentro da API de medições**, na rede usada pelo coletor. Ele verifica:

- Resposta de rede/HTTPS e versão disponibilizada pelo servidor.
- Consulta autenticada ao bucket com o token informado, sem exigir permissão administrativa para listar todos os bancos.
- Measurement, campos presentes e leituras completas.
- Valores ambientais válidos e conversão de pressão de Pa para hPa.
- Identificação de local/sensor ou aplicação dos padrões quando não houver tags.
- Nomes das tags encontradas, para ajudar a configurar a identificação real do sensor sem adivinhar esses campos.
- Horário e idade da leitura mais recente.

O teste não altera o banco remoto e não tenta criar sensores, buckets ou permissões na VPS.

Sem foto ou horário do celular, o resultado geral pode ser **PENDENTE**, mesmo que o acesso à VPS esteja **OK**. Leia os itens individuais. Bucket vazio ou ausência da primeira leitura não é apresentado como token incorreto. Com cadência de dez minutos, pode ser necessário aguardar o sensor produzir o próximo ponto e executar novamente.

Se não houver dados nas últimas 24 horas, é possível aumentar a consulta:

```powershell
.venv\Scripts\python.exe -m scripts.presentation_check --hours 48
```

Isso ajuda a inspecionar o histórico; uma leitura antiga não comprova que o sensor esteja produzindo dados agora.

## 3. Conferir celular e original

No celular, confira data, hora e ajuste automático. Tire uma foto pelo aplicativo de câmera, preferencialmente um copo, vaso ou vaso com planta, com texto legível se quiser demonstrar OCR. A foto sem texto também é válida.

Transfira o **JPEG original** para o computador por USB ou baixe o original enviado ao Drive. Não use print, conversão de HEIC ou imagem comprimida por mensageiro. O diagnóstico não inventa a data ausente e não muda o arquivo original.

Execute o comando abaixo substituindo o caminho e, principalmente, a data e a hora pelo que aparece no celular **no momento em que você executar o comando**:

```powershell
.venv\Scripts\python.exe -m scripts.presentation_check --photo "C:\Fotos\original.jpg" --phone-time "29/11/2026 13:30:00"
```

O horário do exemplo não é uma configuração fixa. Também é aceito `2026-11-29T13:30:00`. Sem deslocamento explícito, o horário informado é interpretado como Rio de Janeiro.

O relatório mostra a referência do computador no início do teste, a diferença do horário informado do celular, a captura extraída do EXIF, a leitura mais recente e a associação prevista. Diferenças são apontadas, nunca corrigidas silenciosamente. O horário HTTP pode pertencer ao proxy da VPS, por isso ele não comprova o relógio do sensor.

Se o EXIF não tiver informação de deslocamento, o programa avisa que usou a regra de Rio de Janeiro. Confira se o celular e a interpretação do horário da câmera estão coerentes. Uma leitura até dez minutos distante pode ser normal pela cadência do sensor; isso não significa que os relógios sejam idênticos.

## 4. Ativar a coleta

Com o acesso conferido:

```powershell
.venv\Scripts\python.exe -m scripts.configure_vps --activate
```

Esse comando ativa o acesso salvo e seleciona a visualização de dados reais. A confirmação da conexão vem do diagnóstico, não apenas da ativação da opção. O coletor relê a configuração em até trinta segundos entre rodadas; leituras já existentes não são duplicadas.

Se os dados não tiverem local nem identificação de sensor, o padrão é **Local da demonstração**, identificador `demonstracao`. Se houver locais externos, configure `site_map` e selecione o mesmo identificador na foto. Veja [INFLUXDB.md](INFLUXDB.md).

## 5. Ensaiar o fluxo completo

```powershell
.venv\Scripts\python.exe -m scripts.presentation_check --photo "C:\Fotos\original.jpg" --phone-time "29/11/2026 13:30:00" --upload
```

Novamente, substitua o horário pelo atual do celular. A opção `--upload`:

1. Entra como operador por OAuth.
2. Envia o original pela API de fotos, preservando a captura EXIF.
3. Solicita a análise e consulta sua conclusão.
4. Confere a associação local com uma leitura real do mesmo local em até dez minutos.
5. Compara o identificador da leitura associada com o encontrado na consulta à VPS. Se chegou uma leitura nova durante o teste, repete a conferência remota.

A foto **permanece no sistema**, com um endereço para abrir e mostrar à banca. O ensaio não apaga fotos ou leituras. Repetir com os mesmos bytes e local reutiliza a chave de envio para evitar duplicações. Se você excluiu essa foto de ensaio, use uma nova captura ou envie novamente pela interface com uma nova solicitação.

Por padrão, o programa aguarda até 90 segundos entre as verificações de processamento e associação, além do tempo das requisições. Você pode escolher outro intervalo, até 900 segundos:

```powershell
.venv\Scripts\python.exe -m scripts.presentation_check --photo "C:\Fotos\original.jpg" --phone-time "29/11/2026 13:30:00" --upload --wait 180
```

Uma foto pode chegar antes da leitura. Se o sensor ainda não leu, a foto fica salva e o resultado é **PENDENTE**; aguarde a próxima leitura e execute novamente. Não é gerada uma medição falsa para fazer o teste passar. Nenhum objeto ou texto reconhecido também pode ser resultado válido da análise; o que precisa ser demonstrado é que o processamento foi executado e seu resultado foi guardado.

Para um local específico, acrescente `--site campo-01`. Use um local cadastrado e coerente com o mapeamento real.

## Ler o resultado

| Resultado | Significado |
|---|---|
| OK | As verificações solicitadas nesta execução passaram. No modo padrão isso não inclui envio; com `--upload`, confira também o item de associação e análise. |
| ATENÇÃO | Informação que precisa de interpretação, como versão não divulgada ou ausência de deslocamento no EXIF. |
| PENDENTE | Falta foto, conferência de horário, primeira leitura, ativação ou conclusão do processamento. |
| ERRO | Falha identificada de rede, acesso, campos, unidades, imagem ou execução do fluxo. |

O processo retorna código 0 para OK, 1 para erro e 2 para pendente. O relatório privado fica em `.local/verificacoes/apresentacao/ultimo-diagnostico.json`, sem token, senha ou bytes da foto. No modo de envio, `flow_verified` só é verdadeiro quando a execução termina OK com análise e associação confirmadas.

Um resultado OK é evidência daquele ensaio. Não garante disponibilidade futura da rede/VPS, que o sensor não será desligado, ou leitura perfeita do OCR. A conferência final precisa acontecer com o acesso, o sensor e o celular que serão usados na apresentação.
