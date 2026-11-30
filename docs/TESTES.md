# Verificar o projeto

## Testes locais

```powershell
.venv\Scripts\python.exe -X utf8 -m scripts.test_local
```

A suíte verifica autenticação, perfis, medições, filtros, associação temporal, fotos, OCR, Drive e entradas do sensor. Não requer a VPS do professor. Os arquivos temporários desta execução são descartados ao terminar; o resultado fica em `.local/verificacoes/pytest.txt`. Testes locais não comprovam acesso à VPS nem autorização Google real.

## Integração com Docker

Prepare o sistema e o modelo conforme o [LEIA-ME](../LEIA-ME.md). Depois:

```powershell
.venv\Scripts\python.exe -X utf8 -m scripts.review_suite
```

Essa revisão interrompe e retoma serviços para verificar falhas e recuperação. Não execute durante uma apresentação nem em paralelo com outras revisões. Para escolher partes:

```powershell
.venv\Scripts\python.exe -X utf8 -m scripts.review_suite --suites environment_check simulator_check mirror_check
```

Os ensaios que criam medições, contas ou fotos registram o estado inicial e removem somente os novos registros de teste reconhecidos ao terminar, inclusive se uma verificação falhar. Fotos sintéticas são reconhecidas pela origem e pelo hash das imagens fixture do projeto; a exclusão passa pela API para remover também arquivos e análises. Fotos e dados existentes, fotos próprias e leituras reais são preservados. Uma interrupção forçada do processo ou desligamento do computador pode impedir a limpeza final.

Logs e capturas ficam em `.local/verificacoes`; `--output` escolhe outra pasta. A coleção `bruno/` contém os testes manuais de API, e `python -m scripts.bruno_env` prepara o ambiente privado. Consulte o LEIA-ME para executar pelo Bruno CLI.

## Sensor e apresentação

- [Conectar o sensor](CONEXAO_SENSOR.md): HTTP, MQTT, escrita no nosso InfluxDB ou consulta remota alternativa.
- [Diagnóstico e foto original](APRESENTACAO.md): conexão, unidades, horários, EXIF, associação e análise.
- `scripts/check_sensor_collection.py`: ensaio com buckets temporários de origem e destino e catálogo SQLite temporário, sem gravar nas leituras do usuário. Verifica consulta sem tags, conversão Pa/hPa, token remoto somente de leitura, retomada em novo processo, deduplicação e remapeamento de local. Remove os buckets e a credencial temporária ao terminar.
- `scripts/check_ocr.py`: comparação do OCR em placas inclinadas/desfocadas, validação de perspectiva, cenas gerais em papel, fundo escuro/colorido e pouca luz e imagens vazias. Usa texto conhecido apenas para conferir o resultado do ensaio; o leitor não recebe a palavra esperada.

Os dois scripts anteriores precisam rodar no ambiente Docker correspondente, pois usam dependências e endereços internos. Envie seus arquivos ao Python do contêiner conforme o ambiente de execução, preservando UTF-8.

Os ensaios locais já cobriram token somente de leitura, bucket vazio, campos ausentes, unidades incompatíveis, falta de EXIF, diferença de relógio, escrita HTTP, broker MQTT temporário, escrita nativa restrita ao bucket de entrada e associação da foto à leitura recebida. Isso não substitui o ensaio com a rede, o sensor e o celular reais.

## Manutenção e segurança

`python -m scripts.audit` verifica os arquivos preparados no Git antes do envio. Não versione `.env`, `.local`, bancos, backups ou pesos do modelo. Backups existentes devem ser preservados até decidir uma política de retenção. Histórico de rodadas e capturas fica nos relatórios privados e no Git, sem repetir resultados de versões antigas neste guia.
