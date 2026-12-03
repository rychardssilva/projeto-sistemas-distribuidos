# Passo a passo para rodar o Observatório Ambiental

Atualizado em 2 de dezembro de 2026. Guia para Windows, PowerShell e terminal do VS Code. Pode ser convertido para PDF.

Na apresentação usaremos **dados simulados no nosso InfluxDB**, fotos originais e associação pelo horário/local. As opções de conexão com a VPS continuam implementadas para referência e para o relatório, mas não são necessárias neste roteiro.

## 1. O que instalar

- Docker Desktop funcionando com contêineres Linux e virtualização habilitada.
- Python 3.12, disponível no terminal.
- Navegador, pasta completa do projeto e internet na preparação inicial.

Não é necessário instalar MongoDB, InfluxDB, SeaweedFS, YOLO ou Tesseract no Windows: eles rodam no Docker. O Google Drive precisa de internet para importar fotos.

## 2. Abrir a pasta

Abra o Docker Desktop e espere iniciar. No PowerShell do VS Code:

```powershell
cd "C:\Users\rycha\OneDrive\Área de Trabalho\Trabalho de SD"
```

Em outro computador, use o caminho da pasta baixada. Confira:

```powershell
Test-Path compose.yaml
python --version
docker version
```

O primeiro deve mostrar `True`; Python deve ser 3.12.x; Docker deve mostrar cliente e servidor. Se necessário, use `py -3.12` em vez de `python` nos comandos do Windows.

## 3. Primeira instalação ou atualização

Execute um comando por vez. Se houver erro, confira antes de continuar.

### 3.1. Preparar Python e configurações

Na primeira vez, crie o ambiente Python:

```powershell
python -m venv .venv
```

Instale/atualize as dependências e prepare as credenciais:

```powershell
.venv\Scripts\python.exe -m pip install -r requirements-base.lock
.venv\Scripts\python.exe scripts/configure.py
```

Não é necessário ativar o ambiente: os comandos usam seu executável diretamente. O configurador preserva as credenciais existentes. Não apague `.env` para atualizar.

### 3.2. Construir os serviços

```powershell
docker compose build
```

A primeira vez pode demorar, especialmente na preparação do Tesseract e das dependências de visão.

### 3.3. Iniciar os bancos, as APIs e o site

```powershell
docker compose up -d mongodb influxdb seaweedfs auth measurements media analysis web nginx drive-importer sensor-collector alerts-worker
```

O `-d` mantém os serviços em segundo plano. O importador do Drive aguarda configuração e autorização; o coletor da VPS pode permanecer aguardando configuração.

### 3.4. Preparar contas e armazenamento

```powershell
.venv\Scripts\python.exe scripts/bootstrap.py
```

Prepara as contas iniciais, locais de exemplo e armazenamento. Não use opções de migração em uma instalação nova.

### 3.5. Preparar o modelo e iniciar as análises

```powershell
docker compose run --rm model-prepare
docker compose up -d analysis-worker
```

YOLOv8n e Tesseract executam automaticamente no worker. O usuário não precisa solicitar cada análise.

### 3.6. Abrir o sistema

```powershell
Start-Process "http://127.0.0.1:8080"
```

Também pode colar o endereço na barra do navegador. Digitar somente a URL no PowerShell não abre o site.

Confira senhas iniciais de `operador` e `leitor`:

```powershell
notepad .local\credentials.txt
```

Cadastros públicos são leitores. Um operador pode conceder o perfil de operador em **Usuários**. Após mudança de perfil, entre novamente. O token do site dura 15 minutos; se expirar, faça novo login.

## 4. Abrir nas próximas vezes

Depois de preparar o computador, basta abrir o Docker Desktop e executar na pasta:

```powershell
docker compose up -d
Start-Process "http://127.0.0.1:8080"
```

Após baixar alterações de código, repita a seção 3 para atualizar as imagens. Para atualizar a aparência no navegador, pressione **Ctrl + F5**.

## 5. Demonstração com fotos no horário atual

Se quiser começar com a lista de medições simuladas vazia, encerre qualquer simulador em execução com **Ctrl + C** e execute:

```powershell
.venv\Scripts\python.exe scripts/clear_measurements.py
```

Digite **LIMPAR** para confirmar e atualize o navegador. A limpeza remove somente medições simuladas; preserva leituras reais, usuários, locais, fotos, análises e histórico de alertas. As fotos podem ficar sem associação até haver novas leituras compatíveis. Depois, execute o comando de geração abaixo.

Escolha um único local para o lote, por exemplo **Estufa 03**, identificador `estufa-03`. Use esse mesmo identificador no simulador, nas fotos e nos alertas. Também pode usar o identificador de outro local já cadastrado no sistema.

### 5.1. Iniciar leituras durante a apresentação

```powershell
docker compose run --rm simulator python -m simulator.run --demo --site estufa-03 --count 30 --interval 10
```

Esse comando gera 30 leituras: envia uma imediatamente e depois aproximadamente a cada 10 segundos, durante cerca de 5 minutos. Cada leitura recebe **o horário real do envio**, sem gerar dias passados ou futuros. Os valores são fictícios e continuam identificados como simulados; o intervalo foi acelerado para a apresentação e não representa o sensor físico.

O terminal fica ocupado enquanto o comando executa. Deixe-o aberto e use outro terminal se precisar. Para encerrar antes do total, pressione **Ctrl + C**; as leituras já salvas permanecem.

Para uma demonstração curta de aproximadamente 90 segundos:

```powershell
docker compose run --rm simulator python -m simulator.run --demo --site estufa-03 --count 10 --interval 10
```

### 5.2. Tirar a foto e enviar

1. Confira se o relógio do celular está correto.
2. Fotografe enquanto o simulador estiver enviando leituras. Prefira texto legível e mantenha o objeto inteiro visível.
3. Envie o JPEG original para a pasta configurada do Drive, ou use o envio manual em **Fotografias**.
4. Selecione **Estufa 03** no destino do Drive ou no envio manual.
5. Aguarde a importação e a análise automática.

A captura vem do EXIF da câmera, não da chegada ao Drive. Não use captura de tela ou cópia pelo WhatsApp como foto própria. A imagem deve respeitar os limites de 10 MiB e 20 megapixels.

O programa associa a leitura mais próxima do mesmo local em até dez minutos antes ou depois da foto. O nome escrito na imagem não determina essa associação. Confira a temperatura, a umidade, a pressão e a diferença entre os horários no detalhe da coleta.

No Drive, ative **busca automática** e salve o destino. O computador e o Docker precisam permanecer ligados. O programa busca novas fotos em rodadas de aproximadamente 30 segundos, além do tempo de envio e processamento. A configuração inicial está no [guia do Drive](docs/GOOGLE_DRIVE.md).

## 6. Demonstrar os alertas ambientais

### 6.1. Configurar as regras antes ou depois de gerar as leituras

Entre como operador em **Alertas**. Salve uma regra por grandeza para **Estufa 03**, origem **Simulados (teste)**:

| Grandeza | Mínimo | Máximo |
|---|---:|---:|
| Temperatura (°C) | 20 | 30 |
| Umidade (%) | 40 | 70 |
| Pressão (hPa) | 1000 | 1020 |

São limites de demonstração, não recomendações de cultivo. Para dados simulados, você pode salvar os limites antes ou depois de gerar as leituras. Na próxima rodada, o sistema reavalia as duas leituras mais recentes elegíveis por sensor, incluindo dados antigos; datas futuras ainda não contam. Para dados reais, continuam valendo as novas leituras posteriores à regra.

### 6.2. Abrir os alertas

Encerre antes o simulador normal com **Ctrl + C**. Não execute dois cenários simultaneamente para o mesmo local e sensor, pois suas leituras se intercalariam.

```powershell
docker compose run --rm simulator python -m simulator.run --demo --site estufa-03 --scenario high --count 2 --interval 10
```

Envia temperaturas 33 e 34 °C, umidades 75 e 80% e pressões 1025 e 1028 hPa. As duas leituras estão acima dos máximos sugeridos.

Aguarde a próxima rodada do worker, aproximadamente 30 segundos após os dados estarem disponíveis, e atualize **Alertas**. Deve haver um alerta ativo para cada regra configurada. O botão **Marcar como ciente** registra que o operador viu; não resolve a condição.

### 6.3. Normalizar os alertas

Sem alterar os limites, execute:

```powershell
docker compose run --rm simulator python -m simulator.run --demo --site estufa-03 --scenario recovery --count 2 --interval 10
```

Envia 25 e 26 °C, 55 e 60% e 1010 e 1012 hPa. Depois da verificação, as ocorrências devem aparecer como **Normalizado**, permanecendo no histórico.

Para demonstrar a condição abaixo do mínimo, depois da normalização:

```powershell
docker compose run --rm simulator python -m simulator.run --demo --site estufa-03 --scenario low --count 2 --interval 10
```

Envia 18 e 17 °C, 30 e 25% e 990 e 985 hPa. Repita o comando `recovery` para normalizar novamente.

Todos os cenários `--demo` usam o mesmo sensor de demonstração por local. Não altere as regras entre os comandos de abertura e normalização: alterar os limites encerra alertas anteriores por configuração e, nos simulados, reavalia os dados existentes; salvar os mesmos valores não reinicia a regra. Para editar uma regra, use **Editar limites** no cartão. Leitores apenas consultam.

### 6.4. Testar usando leituras que já existem

Os comandos `high`, `low` e `recovery` são opcionais: apenas produzem valores conhecidos para facilitar o ensaio. Você pode gerar leituras normalmente e configurar os limites depois pela interface.

1. Consulte as duas leituras mais recentes do **mesmo sensor e local**.
2. Em **Alertas**, escolha esse local, a grandeza e **Simulados (teste)**.
3. Configure um limite ultrapassado pelas duas leituras na mesma direção. Por exemplo, para 25 e 28 °C, use máximo de 24 °C. Se informar um mínimo, ele deve ser menor que o máximo.
4. Salve, aguarde até 30 segundos e atualize a página.

Uma leitura isolada fora do limite não abre o alerta. Duas leituras normais consecutivas normalizam a ocorrência. Valores exatamente iguais ao limite são considerados dentro dele. Sensores, locais e origens não são misturados. Se você usar leituras futuras, espere o horário registrado chegar.

### 6.5. Entender os cartões e as ações

- **Limites configurados:** lista todas as regras e sua quantidade. Cada novo cadastro cria uma regra independente, inclusive para o mesmo local e grandeza. Use **Editar limites** para modificar somente a regra escolhida. Salvar os mesmos valores ao editar não reinicia a regra.
- **Visão geral:** mostra os cartões de alertas ativos, independentemente dos filtros dos gráficos. **Alertas** mostra todos os ativos e até 100 ocorrências encerradas recentes.
- **Quantidade:** informa quantas leituras consecutivas do mesmo sensor confirmaram a condição na sequência mais recente. Não soma todos os picos do histórico. Repetir a verificação não duplica leituras.
- **Lista de leituras:** exibe até cinco, com data, horário, valor e unidade, mais recentes primeiro. Se houver outras, informa quantas ficaram fora da lista.
- **Marcar como ciente:** registra o operador e o horário da ciência. Não resolve nem exclui o alerta.
- **Excluir alerta:** retira a ocorrência da tela e da contagem; mantém a regra. O estado interno impede que os mesmos dados recriem imediatamente a ocorrência. Uma nova condição após normalização pode abrir outro alerta.
- **Excluir limites e alertas:** remove a regra e suas ocorrências, interrompendo aquele monitoramento. Não apaga fotos ou medições.

Somente operadores configuram, editam, marcam ciência ou excluem. Leitores consultam. Exclusões pela tela pedem confirmação.

### 6.6. Diferenciar os motivos de encerramento

| Situação | Resultado |
|---|---|
| Duas novas leituras consecutivas dentro dos limites | **Normalizado** |
| Edição dos limites de uma regra ativa | **Encerrado por novos limites**; a simulação é reavaliada |
| Comando de limpeza das leituras relacionadas | **Leituras removidas**; regras preservadas |
| Marcar ciência | Continua ativo enquanto a condição persistir |

A limpeza guarda os valores já registrados no histórico do alerta. A tela explica que são registros históricos e que a remoção não comprova normalização.

Uma foto associada a uma leitura fora do limite continua disponível, com os mesmos resultados YOLO/OCR. O alerta é ambiental: usa as medições, não uma avaliação de saúde pela foto. A associação usa o local e o horário de captura, com tolerância de dez minutos antes ou depois; enviar a foto mais tarde não altera esse horário.

## 7. Simulação semanal para preencher gráficos

O comando anterior permanece disponível:

```powershell
docker compose run --rm simulator
```

Acrescenta dez leituras aleatórias na semana atual, com locais Estufa 01 até Estufa 05. Pode incluir horários passados ou futuros. Use-o para explorar os gráficos; para fotografar na hora e demonstrar alertas, prefira `--demo`.

Cada execução acrescenta dados. Não apaga os registros anteriores.

## 7.1. Testar diferentes horários na mesma data

O modo `--time-test` envia o lote inteiro imediatamente, sem esperar entre leituras. A primeira recebe o horário atual do PC; as demais avançam a partir dele. Todas ficam na data de hoje, conforme o horário do Rio de Janeiro. Se o lote atravessaria a meia-noite, o comando pede para reduzir quantidade ou intervalo antes de gravar.

**A data não é fixa:** ela acompanha o calendário do computador no dia em que você executar o comando. Confira a data, a hora e o ajuste automático do relógio no Windows antes de testar. O Docker usa o relógio do computador, e o sistema apresenta os horários no padrão do Rio de Janeiro.

Por exemplo, se executar em **05/12 às 14:30**, com intervalo de dois minutos, os registros terão **05/12 às 14:30, 14:32, 14:34** e assim por diante. É somente um exemplo: não é preciso digitar essa data nem alterar o comando a cada dia. Executando em outro dia ou horário, a primeira leitura acompanha aquele novo momento, mantendo os segundos do instante inicial.

| Objetivo | Modo indicado | Comportamento |
|---|---|---|
| Fotografar durante a apresentação e acompanhar alertas | `--demo` | Espera entre envios; cada leitura recebe o horário daquele momento. |
| Criar de uma vez vários horários da mesma data | `--time-test` | Parte do momento da execução e avança os horários sem esperar. |
| Preencher gráficos com dias e locais variados | Sem essas opções | Distribui leituras pela semana atual, podendo incluir horários futuros. |

**De dois em dois minutos (dez leituras, avanço total de 18 minutos):**

```powershell
docker compose run --rm simulator python -m simulator.run --time-test --site estufa-03 --count 10 --interval 120
```

**De cinco em cinco minutos (seis leituras, avanço total de 25 minutos):**

```powershell
docker compose run --rm simulator python -m simulator.run --time-test --site estufa-03 --count 6 --interval 300
```

**De dez em dez minutos (quatro leituras, avanço total de 30 minutos):**

```powershell
docker compose run --rm simulator python -m simulator.run --time-test --site estufa-03 --count 4 --interval 600
```

**Um intervalo de 25 minutos entre duas leituras:**

```powershell
docker compose run --rm simulator python -m simulator.run --time-test --site estufa-03 --count 2 --interval 1500
```

Esse último permite testar uma foto no meio de uma lacuna: 12 minutos e 30 segundos depois da primeira leitura fica fora da tolerância de ambas. Mas outras leituras já salvas no mesmo local podem ser associadas. Para isolar o teste, use um local de teste cadastrado ou confira todas as leituras desse local. Uma foto tirada logo ao executar o comando pode se associar à primeira leitura, que é do horário atual.

Para conferir os horários antes de gravar, acrescente `--preview` ao comando. Repetir um comando parte novamente do horário atual e acrescenta outro lote; não apaga os anteriores.

Exemplo completo de conferência, sem gravar dados:

```powershell
docker compose run --rm simulator python -m simulator.run --time-test --site estufa-03 --count 10 --interval 120 --preview
```

O preview usa o momento em que ele próprio é executado. Ao executar novamente sem `--preview`, o lote começa no novo horário atual, e não exatamente no horário mostrado pelo preview anterior.

Essas datas futuras são cenários fictícios para testar a associação. Os alertas as ignoram até chegar o horário registrado. Para fotos e alertas acompanhando o relógio enquanto a apresentação acontece, continue usando `--demo`.

## 8. Mostrar vazio e preencher novamente

Pare os simuladores antes de limpar:

```powershell
.venv\Scripts\python.exe scripts/clear_measurements.py
```

Digite **LIMPAR** para confirmar. Apaga somente medições simuladas; preserva usuários, fotos, análises e leituras reais. Fotos podem ficar sem associação após a limpeza. Esse comando não zera o histórico dos alertas, que registra o que aconteceu anteriormente.

Atualize o navegador. Depois execute o cenário semanal ou o modo `--demo` para preencher novamente. Em **Consultas**, selecione a data de hoje para as leituras da apresentação e o mesmo local das fotos.

### Limpeza das leituras e alertas

O comando `python scripts/clear_measurements.py` encerra os alertas ativos de simulação com o motivo **Leituras removidas**. Preserva as regras, os valores salvos no histórico, as fotos e as leituras reais. Esse encerramento não significa normalização. O verificador de alertas é pausado durante a limpeza e retomado se estava funcionando; novas leituras podem abrir novas ocorrências.

### Apagar somente o modo de demonstração

Encerre os simuladores e execute em uma única linha:

```powershell
.venv\Scripts\python.exe scripts/clear_measurements.py --demo-only
```

Confirme digitando **LIMPAR**. Remove leituras do modo `--demo` de todos os dias e locais, incluindo seus cenários `high`, `low` e `recovery`. Preserva os cenários semanais, `--start`, `--time-test`, fotos, regras e leituras reais. Encerra somente os alertas ativos dos sensores demo removidos. As leituras preservadas continuam sendo simuladas e servem de evidência do funcionamento da associação.

## 9. Conferir análises e corrigir OCR

YOLOv8n prioriza copos, vasos e plantas em vasos. O Tesseract tenta ler os recortes; sem texto legível, tenta outras regiões e a imagem geral. Fontes cursivas, superfícies curvas, reflexos e desfoque ainda podem falhar. A confiança das caixas é do detector de objetos, não a certeza do texto.

Como operador, abra a coleta e use **Editar texto reconhecido** para revisar. O original automático e o histórico são preservados. Leitores veem o resultado, mas não editam.

## 10. Desligar e diagnosticar

Para desligar sem apagar dados:

```powershell
docker compose stop
```

**Não use `docker compose down -v` apenas para desligar:** esse comando remove volumes com os dados.

Conferir os serviços:

```powershell
docker compose ps
docker compose logs --tail 30 web measurements alerts-worker
docker compose logs --tail 30 analysis-worker drive-importer
```

| Problema | Conferência |
|---|---|
| Docker não responde | Abra o Docker Desktop e espere iniciar. |
| Site não abre | Confira serviços, porta 8080 e se está na pasta com `compose.yaml`. |
| Foto não chega | Confira conta Google, pasta, busca ativada e serviço `drive-importer`. |
| Foto não associa | Use `--demo`, o mesmo local e EXIF com horário correto. |
| Alerta não abre | Origem simulada, mesmo local, duas leituras elegíveis mais recentes do mesmo sensor fora do mesmo limite e nenhum horário futuro ou cenário normal concorrente. |
| Alerta continua ativo | Envie duas leituras `recovery` depois das anormais e espere o worker. |
| Análise não termina | Confira `analysis-worker` e pesos do modelo. |

As opções HTTP, MQTT, escrita InfluxDB e consulta à VPS continuam preservadas. Para explicá-las no relatório, consulte [Conexão do sensor](docs/CONEXAO_SENSOR.md) e [InfluxDB](docs/INFLUXDB.md). Nenhuma credencial de VPS é necessária para esta demonstração simulada.

Não publique `.env`, `.local`, credenciais Google, bancos ou backups.
