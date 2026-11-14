# Relatório técnico

O projeto relaciona eventos temporais e fotografias em uma aplicação acadêmica distribuída. A ambiguidade inicial foi resolvida pelo plano autorizado: sensores simulados, OAuth 2.0, SeaweedFS em substituição ao MinIO, Python nos serviços próprios e processamento real YOLO/Tesseract.

A separação de responsabilidades está descrita em ARQUITETURA.md. MongoDB oferece coleção temporal, mas não a unicidade necessária à chave de ingestão; por isso o serviço usa coleção comum de controle, escritor único e recuperação pelo identificador. Não se afirma exactly-once universal.

Fotografia e metadado não compartilham transação. Estados intermediários tornam falhas visíveis e reconciliáveis. A análise é assíncrona, durável e protegida por lease com posse; o usuário pode ver a foto antes do resultado. OAuth centraliza concessão, mas cada API aplica escopo/recurso. Auth indisponível causa negação segura.

Testes reais e métricas estão em TESTES.md e evidencias/. A classificação das 12 fixtures foi 12/12, mas isso não mede precisão em fotografias. A primeira foto CC0 não teve detecções acima do limiar, apesar de conter uma planta em vaso: erro real do modelo preservado. Ausência de objetos e OCR vazio são distintos de falha técnica.

Limites: host único, bancos sem replicação, um worker CPU, conjunto fotográfico final incompleto, sem diagnóstico de plantas ou validação física do sensor. O sistema é compartilhado por um grupo; não oferece isolamento por organização. Fontes, licenças e auxílio de IA estão identificados em FONTES.md e NOTICE.md.
