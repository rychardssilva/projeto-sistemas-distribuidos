# Fontes, atribuição e licenças

## Referência ambiental BME280

Integração externa opcional: [API Flux do InfluxDB 2](https://docs.influxdata.com/influxdb/v2/query-data/execute-queries/influx-api/), usando Requests e CSV da biblioteca padrão Python. Validação de compatibilidade feita em contêiner temporário oficial `influxdb:2.7.12`; não substitui o teste com o banco do professor. Nenhum driver InfluxDB adicional foi copiado ou necessário.

Documentação primária Bosch Sensortec consultada para a nova versão:

- [Produto BME280](https://www.bosch-sensortec.com/en/products/environmental-sensors/humidity-sensors-bme280): grandezas, pressão 300–1100 hPa e temperatura −40 a 85 °C.
- [Datasheet BME280](https://www.bosch-sensortec.com/media/boschsensortec/downloads/datasheets/bst-bme280-ds002.pdf): especificações e condições das medições.

As faixas sintéticas de pressão (995–1025 hPa no cenário semanal e 990–1030 hPa no modo de intervalo fixo/tempo real) são escolhas do simulador, não dados coletados pelo Victor nem afirmações de calibração. Não foi usado driver de hardware nesta implementação. A umidade é relativa do ar, não umidade do solo.

Registro de implementação em 14/11/2026. Nenhum código externo é apresentado como criação original do grupo. Código de integração escrito com auxílio de OpenAI Codex; revisão humana acadêmica pendente. Documentação consultada e APIs inspecionadas na instalação real. URLs de documentação Authlib retornaram 404 na ferramenta de navegação; contratos foram conferidos no código instalado da versão 1.6.5.

| Recurso / autor | Versão adotada | Origem oficial | Licença | Uso / adaptação |
|---|---|---|---|---|
| tzdata / Python Software Foundation | 2025.2 | https://pypi.org/project/tzdata/2025.2/ | Apache-2.0 | Base de fusos para calcular a semana do Rio de Janeiro também no Windows. |
| Python / PSF | 3.12.10 | https://www.python.org/ | PSF | Todos os serviços; sem modificação do runtime |
| Flask / Pallets | 3.1.2 | https://flask.palletsprojects.com/ | BSD-3-Clause | APIs e páginas próprias |
| Jinja / Pallets | 3.1.6 resolvida | https://jinja.palletsprojects.com/ | BSD-3-Clause | Templates próprios em services/web/templates |
| Werkzeug / Pallets | inventário resolvido | https://werkzeug.palletsprojects.com/ | BSD-3-Clause | HTTP e hash scrypt |
| Authlib / Authlib contributors | 1.6.5 | https://github.com/authlib/authlib | BSD-3-Clause | AuthorizationServer, grants e CodeChallenge; modelos SQLite próprios segundo contratos da biblioteca |
| Requests / PSF | 2.32.5 | https://requests.readthedocs.io/ | Apache-2.0 | Comunicação HTTP com timeout |
| PyMongo / MongoDB | 4.15.4 | https://pymongo.readthedocs.io/ | Apache-2.0 | Bancos de medições, mídia e análise |
| MongoDB Community / MongoDB | 8.0.16 | https://www.mongodb.com/docs/v8.0/core/timeseries-collections/ | SSPL-1.0 | Time series; imagem oficial mongo |
| SeaweedFS / Chris Lu e contribuidores | 3.98 | https://github.com/seaweedfs/seaweedfs/wiki/Amazon-S3-API | Apache-2.0 | Servidor S3, imagem chrislusf/seaweedfs; configuração própria |
| boto3 / AWS | 1.40.72 | https://boto3.amazonaws.com/v1/documentation/api/latest/index.html | Apache-2.0 | Cliente S3 e backup de objetos |
| Pillow / python-pillow | 12.0.0 | https://pillow.readthedocs.io/ | MIT-CMU | Validação, EXIF, pré-processamento OCR e fixtures |
| Gunicorn / contribuidores | 23.0.0 | https://gunicorn.org/ | MIT | WSGI, um processo e oito threads por API |
| Ultralytics / Ultralytics | 8.3.228 | https://github.com/ultralytics/ultralytics/tree/v8.3.228 | AGPL-3.0 | Inferência CPU, sem treinamento ou alteração da biblioteca |
| YOLOv8n / Ultralytics | release assets v8.3.0 | https://github.com/ultralytics/assets/releases/download/v8.3.0/yolov8n.pt | AGPL-3.0 | Pesos COCO; hash conferido por scripts/prepare_model.py e registrado localmente |
| PyTorch / PyTorch contributors | 2.9.1 CPU | https://pytorch.org/ | BSD-3-Clause | Inferência, distribuição CPU oficial |
| torchvision / PyTorch contributors | 0.24.1 CPU | https://github.com/pytorch/vision | BSD-3-Clause | Operadores de visão |
| Tesseract / contribuidores | 5.5.4 | https://github.com/tesseract-ocr/tesseract/releases/tag/5.5.4 | Apache-2.0 | Fonte compilada no Docker; OCR por+eng nos recortes |
| tessdata / Tesseract | pacote Debian, inventário | https://github.com/tesseract-ocr/tessdata | Apache-2.0 | Dados eng/por/osd |
| pytesseract / madmaze | 0.3.13 | https://github.com/madmaze/pytesseract | Apache-2.0 | Wrapper Python; não substitui mecanismo OCR |
| Nginx / contribuidores | 1.28.0-alpine | https://nginx.org/en/docs/ | BSD-2-Clause | Entrada única, configuração própria |
| Docker / Moby e Compose | Docker e Compose instalados no host | https://docs.docker.com/compose/ | Apache-2.0 (Engine/Compose); termos próprios do Desktop | Orquestração local; sem hospedagem paga |
| Debian | bookworm | https://www.debian.org/ | Múltiplas licenças por pacote | Base de contêiner, inventário dpkg |
| pytest / pytest-dev | 8.4.2 | https://docs.pytest.org/ | MIT | Testes locais reais de Authlib/SQLite e domínio |
| PyYAML / yaml | 6.0.3 | https://pyyaml.org/ | MIT | Dependência usada pela biblioteca de visão |
| DejaVu / contribuidores | pacote Debian | https://dejavu-fonts.github.io/ | Bitstream Vera e domínio público conforme arquivo da fonte | Fixtures no Linux; no Windows script pode usar Arial local, sem redistribuir arquivo de fonte |
| Fixtures / projeto | Pillow e código próprio com auxílio de Codex | tests/fixtures/README.md | AGPL-3.0-or-later | Três imagens sintéticas para teste de OCR e upload |

As versões completas de dependências Python estão em requirements-base.lock e requirements-vision.lock. As licenças dos pacotes permanecem nas distribuições instaladas. Os pacotes Debian e suas licenças são fornecidos pelo sistema da imagem; não foram reatribuídos ao grupo.

## Fotografias

O [manifesto](../datasets/photos/manifest.json) e o [README das fotos](../datasets/photos/README.md) acompanham os arquivos e registram autor, origem, licença, alterações, hashes e prompts. Há 12 fotos autorizadas do Wikimedia Commons e quatro adaptações por OpenAI image_gen de fontes CC0. Não são fotos próprias do grupo nem prova de captura contemporânea. As alterações por IA foram identificadas; não se afirma que os fotógrafos originais criaram as etiquetas adicionadas.

## Interface e testes

Playwright 1.56.0, Microsoft, Apache-2.0: https://github.com/microsoft/playwright-python. Os testes usam o Microsoft Edge instalado, sem redistribuí-lo. O visual e a ilustração SVG da interface são código próprio com auxílio de Codex.

Referências de projeto: [OAuth RFC 9700](https://www.rfc-editor.org/rfc/rfc9700.html), [PKCE RFC 7636](https://www.rfc-editor.org/rfc/rfc7636.html), [YOLOv8](https://docs.ultralytics.com/models/yolov8/). Código próprio sob AGPL-3.0-or-later; dependências e imagens mantêm suas licenças.

## Ferramentas e requisitos da atualização de novembro

- JWT: [RFC 7519](https://www.rfc-editor.org/rfc/rfc7519), implementado com Authlib existente, algoritmo HS256 fixado e validação centralizada.
- Tesseract [5.5.4](https://github.com/tesseract-ocr/tesseract/releases/tag/5.5.4), Apache-2.0: fonte oficial compilada no Docker com SHA256 `a8dbf8b8c8ee427ff6ad1d99116502feaf59440af1adb893caf60a6576826cf4`.
- [Bruno CLI 4.3.0](https://github.com/usebruno/bruno), MIT: testes em arquivos .bru; [opções oficiais do CLI](https://docs.usebruno.com/bru-cli/run/options). Dependência de desenvolvimento, não de execução dos microsserviços.
- [PlantUML 1.2026.10](https://github.com/plantuml/plantuml/releases/tag/v1.2026.10), GPL-3.0: renderização local dos diagramas UML em SVG. Não é serviço da aplicação.
- Requisitos acadêmicos: planejamento da turma, versão 6 de 17/11/2026, fornecido pelo grupo. Escolhas de outros grupos não foram tratadas como obrigação de trocar Python, MongoDB ou SQLite.


## Google Drive e gráficos

Integração própria em Python/Requests com a API Google Drive v3: [busca em pastas](https://developers.google.com/workspace/drive/api/guides/search-files), [listagem e paginação](https://developers.google.com/workspace/drive/api/reference/rest/v3/files/list), [download dos bytes originais](https://developers.google.com/workspace/drive/api/guides/manage-downloads), [OAuth Web e refresh token](https://developers.google.com/identity/protocols/oauth2/web-server). O acesso é de leitura; a autorização do grupo ainda precisa ser configurada. A biblioteca cryptography, já presente nas dependências, fornece Fernet para proteger os segredos persistidos.

Os gráficos da dashboard são implementados no próprio projeto com SVG, JavaScript e Intl do navegador, sem biblioteca de gráficos ou CDN externo. A imagem do Data Explorer enviada pelo usuário foi referência funcional, sem copiar interface, código ou dados do professor.

## InfluxDB local e OCR — 29/11/2026

- [InfluxDB OSS 2: instalação Docker](https://docs.influxdata.com/influxdb/v2/install/use-docker-compose/), [escrita HTTP](https://docs.influxdata.com/influxdb/v2/get-started/write/) e [exclusão](https://docs.influxdata.com/influxdb/v2/write-data/delete-data/). Imagem oficial `influxdb:2.7.12`; APIs Flux e line protocol acessadas com Requests.
- [Tesseract: melhoria da imagem, inclinação e segmentação](https://tesseract-ocr.github.io/tessdoc/ImproveQuality.html). A implementação própria compara modos 11, 6 e 7, escala e contraste, procurando placas claras com OpenCV e corrigindo perspectiva. Nenhuma palavra é gerada por modelo de linguagem ou dicionário de correção.

## Entradas do sensor

- [Eclipse Paho MQTT Python](https://eclipse.dev/paho/clients/python/docs/), biblioteca `paho-mqtt` 2.1.0, licença EPL-2.0/EDL-1.0: assinatura MQTT, TLS e confirmação manual depois da persistência. [Referência do cliente](https://eclipse.dev/paho/files/paho.mqtt.python/html/client.html).
- [Escrita InfluxDB 2](https://docs.influxdata.com/influxdb/v2/api/write/) e [credenciais com permissões por bucket](https://docs.influxdata.com/influxdb/v2/api/authorizations-api-tokens/): bucket de entrada local e token restrito à escrita; a normalização continua no nosso coletor.
- O broker Eclipse Mosquitto usado no ensaio de integração é temporário e não faz parte da instalação normal. Em uso real, o assinante conecta ao broker fornecido pelo professor.
