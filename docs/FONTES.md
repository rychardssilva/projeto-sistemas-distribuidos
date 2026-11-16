> Escopo atual: BME280 simulado, pressão em hPa e análise de cenas. Consulte [a especificação atual](MONITORAMENTO_AMBIENTAL.md). Critérios anteriores de etiquetas são históricos.

# Fontes, atribuição e licenças

## Referência ambiental BME280

Documentação primária Bosch Sensortec consultada para a nova versão:

- [Produto BME280](https://www.bosch-sensortec.com/en/products/environmental-sensors/humidity-sensors-bme280): grandezas, pressão 300–1100 hPa e temperatura −40 a 85 °C.
- [Datasheet BME280](https://www.bosch-sensortec.com/media/boschsensortec/downloads/datasheets/bst-bme280-ds002.pdf): especificações e condições das medições.

O cenário de 990–1030 hPa é escolha do simulador, não dado coletado pelo Victor nem afirmação de calibração. Não foi usado driver de hardware nesta implementação. A umidade é relativa do ar, não umidade do solo.

Registro de implementação em 14/11/2026. Nenhum código externo é apresentado como criação original do grupo. Código de integração escrito com auxílio de OpenAI Codex; revisão humana acadêmica pendente. Documentação consultada e APIs inspecionadas na instalação real. URLs de documentação Authlib retornaram 404 na ferramenta de navegação; contratos foram conferidos no código instalado da versão 1.6.5.

| Recurso / autor | Versão adotada | Origem oficial | Licença | Uso / adaptação |
|---|---|---|---|---|
| Python / PSF | 3.12.10 | https://www.python.org/ | PSF | Todos os serviços; sem modificação do runtime |
| Flask / Pallets | 3.1.2 | https://flask.palletsprojects.com/ | BSD-3-Clause | APIs e páginas próprias |
| Jinja / Pallets | 3.1.6 resolvida | https://jinja.palletsprojects.com/ | BSD-3-Clause | Templates próprios em services/web/templates |
| Werkzeug / Pallets | inventário resolvido | https://werkzeug.palletsprojects.com/ | BSD-3-Clause | HTTP e hash scrypt |
| Authlib / Authlib contributors | 1.6.5 | https://github.com/authlib/authlib | BSD-3-Clause | AuthorizationServer, grants e CodeChallenge; modelos SQLite próprios segundo contratos da biblioteca |
| Requests / PSF | 2.32.5 | https://requests.readthedocs.io/ | Apache-2.0 | Comunicação HTTP com timeout |
| PyMongo / MongoDB | 4.15.4 | https://pymongo.readthedocs.io/ | Apache-2.0 | Bancos de medições, mídia e análise |
| MongoDB Community / MongoDB | 8.0.16 | https://www.mongodb.com/docs/v8.0/core/timeseries-collections/ | SSPL-1.0 | Time series; imagem oficial mongo |
| SeaweedFS / Chris Lu e contribuidores | 3.97 | https://github.com/seaweedfs/seaweedfs/wiki/Amazon-S3-API | Apache-2.0 | Servidor S3, imagem chrislusf/seaweedfs; configuração própria |
| boto3 / AWS | 1.40.72 | https://boto3.amazonaws.com/v1/documentation/api/latest/index.html | Apache-2.0 | Cliente S3 e backup de objetos |
| Pillow / python-pillow | 12.0.0 | https://pillow.readthedocs.io/ | MIT-CMU | Validação, EXIF, pré-processamento OCR e fixtures |
| Gunicorn / contribuidores | 23.0.0 | https://gunicorn.org/ | MIT | WSGI, um processo e oito threads por API |
| Ultralytics / Ultralytics | 8.3.228 | https://github.com/ultralytics/ultralytics/tree/v8.3.228 | AGPL-3.0 | Inferência CPU, sem treinamento ou alteração da biblioteca |
| YOLO11n / Ultralytics | release assets v8.3.0 | https://github.com/ultralytics/assets/releases/download/v8.3.0/yolo11n.pt | AGPL-3.0 | Pesos COCO; SHA-256 em evidencias/yolo11n.json |
| PyTorch / PyTorch contributors | 2.9.1 CPU | https://pytorch.org/ | BSD-3-Clause | Inferência, distribuição CPU oficial |
| torchvision / PyTorch contributors | 0.24.1 CPU | https://github.com/pytorch/vision | BSD-3-Clause | Operadores de visão |
| Tesseract / contribuidores | pacote Debian, inventário | https://tesseract-ocr.github.io/tessdoc/ | Apache-2.0 | OCR por+eng, instalado no worker |
| tessdata / Tesseract | pacote Debian, inventário | https://github.com/tesseract-ocr/tessdata | Apache-2.0 | Dados eng/por/osd |
| pytesseract / madmaze | 0.3.13 | https://github.com/madmaze/pytesseract | Apache-2.0 | Wrapper Python; não substitui mecanismo OCR |
| Nginx / contribuidores | 1.28.0-alpine | https://nginx.org/en/docs/ | BSD-2-Clause | Entrada única, configuração própria |
| Docker / Moby e Compose | versões em AMBIENTE.md | https://docs.docker.com/compose/ | Apache-2.0 (Engine/Compose); termos próprios do Desktop | Orquestração local; sem hospedagem paga |
| Debian | bookworm | https://www.debian.org/ | Múltiplas licenças por pacote | Base de contêiner, inventário dpkg |
| pytest / pytest-dev | 8.4.2 | https://docs.pytest.org/ | MIT | Testes locais reais de Authlib/SQLite e domínio |
| PyYAML / yaml | 6.0.3 | https://pyyaml.org/ | MIT | Ferramenta de desenvolvimento para contratos/configuração |
| DejaVu / contribuidores | pacote Debian | https://dejavu-fonts.github.io/ | Bitstream Vera e domínio público conforme arquivo da fonte | Fixtures no Linux; no Windows script pode usar Arial local, sem redistribuir arquivo de fonte |
| Fixtures / projeto | scripts/demo_dataset.py | datasets/demo/manifest.json | AGPL-3.0-or-later para código e imagens geradas | 12 imagens sintéticas; texto esperado declarado |

Dependências transitivas (NumPy, OpenCV, SciPy, matplotlib, cryptography, botocore e outras): versões, URLs e declarações de licença coletadas diretamente dos metadados em `evidencias/auth-packages.json` e `evidencias/analysis-worker-packages.json`; arquivos freeze registram a resolução completa. Pacotes Debian em `evidencias/worker-debian-packages.txt`. As licenças completas permanecem nas distribuições instaladas; campos de metadados ausentes não significam ausência de licença.

Referências de projeto: [RFC 9700](https://www.rfc-editor.org/rfc/rfc9700.html), [PKCE RFC 7636](https://www.rfc-editor.org/rfc/rfc7636.html), [modelo YOLO11](https://docs.ultralytics.com/models/yolo11/), [licença Ultralytics](https://www.ultralytics.com/license). Citação acadêmica não substitui cumprimento das licenças.

### Fotografia real de ensaio

Atualização 15/11/2026: 12 fotografias do Wikimedia Commons e 4 adaptações por IA em [datasets/photos/README.md](../datasets/photos/README.md), com uma entrada por recurso. O [manifesto](../datasets/photos/manifest.json) registra autor, licença individual (CC0 ou CC BY-SA 4.0), URL original, URL do download/miniatura, SHA-256, data de acesso e alterações. API oficial consultada: https://commons.wikimedia.org/w/api.php. Scripts prepare_photo_dataset/finalize_photo_dataset são próprios. Nenhuma fotografia foi atribuída ao grupo.

As quatro etiquetas digitais foram criadas com a ferramenta integrada OpenAI image_gen, usando a skill imagegen, a partir de fontes CC0. Prompts completos e vínculo ao original estão no manifesto; imagens salvas no repositório, sem edição raster por Python. Outros pixels podem ter sido reconstruídos pela IA, por isso elas são classificadas como adaptações digitais, não fotografias físicas com etiqueta. O nome/versão interna do modelo de geração não foi exposto pela ferramenta e não foi inventado.

- Autor: Iswaryadhamodharan2001; origem: https://commons.wikimedia.org/wiki/File:Plant_at_pot.jpg.
- Licença: CC0-1.0, conferida na página de origem; acesso em 14/11/2026.
- Arquivo inalterado: datasets/demo/real-plant-cc0.jpg; URL e SHA-256 no real-photo-manifest.json.
- Finalidade: executar ambas as ferramentas em uma foto real autorizada. Horário de cenário explicitamente distinto da captura original. Não é foto própria do grupo.

### Ferramentas de interface

- Playwright Python 1.56.0, Microsoft, Apache-2.0: https://github.com/microsoft/playwright-python. Usado por scripts/browser_test.py, sem modificação da biblioteca; transitivas pyee/greenlet registradas no inventário host.
- Microsoft Edge instalado no host, Microsoft, termos próprios: https://www.microsoft.com/edge. Usado somente para teste headless, não redistribuído.
