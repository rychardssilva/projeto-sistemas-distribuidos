# Autoria e recursos externos

Implementação acadêmica assistida por OpenAI Codex. O grupo deve revisar o código, os resultados e a regra de atribuição de IA aplicável à disciplina antes da entrega.

Código próprio disponibilizado sob GNU AGPL versão 3 ou posterior, conforme LICENSE. Bibliotecas, infraestrutura, fontes tipográficas e pesos mantêm seus próprios direitos e licenças. A integração utiliza Ultralytics YOLO sob AGPL-3.0, sem licença comercial adquirida. Na distribuição acadêmica, fornecer o código-fonte correspondente e estes avisos aos destinatários e usuários conforme a licença. O repositório permanece privado; não foi publicada aplicação externa.

Consulte docs/FONTES.md e os arquivos requirements-base.lock/requirements-vision.lock para autoria, finalidade, versões e metadados. MongoDB Community é SSPL; SeaweedFS e Tesseract são Apache-2.0. Não reivindicar autoria de bibliotecas ou modelos prontos.

A entrada MQTT utiliza Eclipse Paho MQTT Python 2.1.0, disponibilizado sob EPL-2.0/EDL-1.0. O broker Eclipse Mosquitto foi usado somente nos ensaios locais; a instalação normal pode conectar ao broker fornecido pelo professor.

As imagens fixture-*.png são sintéticas, geradas pelo script do projeto para ensaio funcional. Não representam fotografias de vasos reais, nem validam precisão de detecção YOLO no cenário final.

O conjunto datasets/photos contém imagens de terceiros com licenças individuais: CC0 e CC BY-SA 4.0. Autor, fonte, licença e alterações estão no README e manifesto desse diretório, que acompanham a distribuição. A licença do código não substitui a dessas imagens. Quatro versões edited-*.png são adaptações por OpenAI image_gen de fontes CC0; a inserção das etiquetas é artificial e não foi realizada pelos fotógrafos originais. Não foram usadas para alegar precisão em etiquetas físicas.
