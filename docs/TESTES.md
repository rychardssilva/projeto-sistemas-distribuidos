# Verificar o projeto

## Gráficos interativos — 23/11/2026

A apresentação foi ajustada para linhas com marcadores, com **Por leitura** como escala principal (ordem de captura independente por local, espaçamento uniforme) e **Por horário** como alternativa temporal. A inspeção no navegador confirmou linhas conectadas, alternância das escalas, preservação dos horários reais no detalhe, zoom, legenda, toque e ausência de erro JavaScript. Os valores e estatísticas não foram alterados.

Verificação no Edge com a aplicação Docker: três gráficos, zoom por botões e arraste, restauração, mostrar/ocultar séries pela legenda, valor exato por mouse, navegação por teclado, toque e largura móvel de 390 px. O período vazio desabilita os controles; zoom e legenda preservam as estatísticas do período. Não houve erro JavaScript nem alteração das leituras armazenadas. Capturas locais: `.local/verificacoes/chart-interactive-desktop.png` e `chart-interactive-mobile.png`.

Na revisão manual, o usuário confirmou Docker/Nginx e persistência, acesso/perfis/logout, locais monitorados e a simulação aleatória. A espera real de quinze minutos para a expiração do token continua adiada. A apresentação atualizada dos gráficos deve ser conferida pelo grupo.

## Fotos pelo Drive e dashboard — 21/11/2026

A atualização passou em **103 testes locais** e **13 requisições/testes no Bruno**. Os testes novos cobrem cifragem e não divulgação de credenciais, acesso exclusivo de operador, estado OAuth vinculado ao usuário e consumido uma única vez, validação de pasta, retomada, duplicações, EXIF obrigatório, limite de download e renovação de token interno sem perder a chave de idempotência.

A integração adicional utilizou respostas Google emuladas com Auth/JWT, APIs, MongoDB e SeaweedFS reais. Um local personalizado foi cadastrado e validado, duas cópias resultaram em uma única foto, o original preservou bytes e EXIF, a análise foi agendada e a imagem sem data de câmera foi recusada. A repetição da busca não criou outra foto. Os registros, arquivos e o local temporário foram removidos ao terminar; a configuração Google do programa não foi substituída por credenciais fictícias.

O navegador Edge verificou login, três gráficos SVG, filtros, página de configuração e apresentação em 390 px, sem erro JavaScript ou rolagem horizontal na página. As capturas estão em `.local/verificacoes/dashboard-drive-desktop.png`, `dashboard-drive-mobile.png`, `drive-config-desktop.png` e `drive-config-mobile.png`.

A conta Google real e a transferência por um celular físico ainda precisam ser autorizadas e ensaiadas pelo grupo. O teste com provedor emulado valida a integração interna, mas não comprova o consentimento OAuth nem a preservação do EXIF por um aparelho específico. Alertas continuam fora desta atualização.

## Consulta direta e credenciais separadas — 21/11/2026

A suíte completa desta alteração passou em **89 testes**. A integração adicional usou um InfluxDB OSS 2.7.12 temporário e isolado: consulta por período com JWT real, conversão Pa/hPa, instante final inclusivo, associação em 600 segundos e rejeição em 601 segundos, bloqueio de ingestão no modo real e contagem MongoDB inalterada. O token externo somente de leitura foi impedido de escrever no InfluxDB. Isso não comprova conexão com a VPS do professor, cujo acesso continua pendente.

No SeaweedFS 3.98, foram comprovados envio pela credencial de escrita, recuperação pela credencial de leitura, rejeição de envio/exclusão pelo leitor e rejeição de recuperação pelo escritor, com HTTP 403. O arquivo temporário de verificação foi removido. Uma foto existente foi recuperada pela API com seu SHA256 preservado. Nginx, JWT e simulação local também foram conferidos.

O SeaweedFS foi atualizado de 3.97 para 3.98 porque a implementação de verificação SigV4 anterior exigia Write também para requisições de leitura assinadas. A correção permite manter leitura e escrita separadas sem conceder escrita ao leitor. Consulte o código oficial de [3.97](https://github.com/seaweedfs/seaweedfs/blob/3.97/weed/s3api/auth_signature_v4.go) e [3.98](https://github.com/seaweedfs/seaweedfs/blob/3.98/weed/s3api/auth_signature_v4.go).

Prepare a `.venv` conforme o LEIA-ME. Os testes atuais cobrem login e perfis, API ambiental, uploads, associação temporal, dados antigos, OCR/YOLO, simulador e espelho local. As três imagens sintéticas necessárias ficam em tests/fixtures; fotos opcionais ficam em datasets/photos com suas atribuições.

## Verificação rápida

```powershell
.venv\Scripts\python -X utf8 -m scripts.test_local
.venv\Scripts\python -X utf8 -m scripts.smoke
```

O primeiro testa regras locais; o segundo usa o sistema real e cria registros de teste. Docker e modelo precisam estar preparados para as verificações de integração.

## Revisão completa

```powershell
.venv\Scripts\python -X utf8 -m scripts.review_suite
```

Essa revisão interrompe e retoma temporariamente serviços para verificar falhas e recuperação. Não execute durante uma apresentação. Os dados e registros de teste são preservados. Para escolher partes, use `--suites`, por exemplo `--suites environment_check legacy_check mirror_check`.

Logs, capturas e resultados são gravados em `.local/verificacoes`, sem acumular documentos no Git. `--output` do review_suite permite escolher outra pasta. O script `audit` confere os arquivos preparados no Git antes do envio.

Para avaliar as fotos autorizadas: `python -m scripts.evaluate_photos` com o ambiente preparado. Cada rodada cria tarefas novas, registra os erros do modelo e salva o relatório localmente. Isso não é validação do hardware ou precisão de campo.

Os relatórios históricos de revisões continuam no histórico do Git; a pasta atual contém apenas as instruções e testes mantidos.

## Verificação dos requisitos atualizados

A suíte inclui JWT adulterado e sem assinatura, revogação após mudança de perfil, bloqueio de cadastro com escrita, data EXIF, ausência de metadados em foto própria, OCR somente em objetos-alvo, coordenadas dos recortes e limites inclusivos do período. A coleção `bruno/` usa o ambiente privado gerado por `python -m scripts.bruno_env`; o LEIA-ME descreve a execução pelo Bruno CLI 4.3.0. O relatório técnico referencia os diagramas UML e os pontos explicitamente adiados.
