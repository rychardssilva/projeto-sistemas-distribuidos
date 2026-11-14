# Decisões preservadas e detalhes operacionais

- Python 3.12.10, disponível no host e fixado na imagem, em lugar de avaliar 3.11; compatibilidade verificada pelos testes.
- Flask/Jinja, Authlib, MongoDB time series, SeaweedFS S3, YOLO11n e Tesseract conforme plano.
- Um processo Gunicorn com threads por serviço; mutex serializa ingestão e upload. Não aumentar réplicas/escritores sem redesenhar exclusão distribuída.
- Sessões web e auth em SQLite com identificador opaco no cookie. Códigos e tokens OAuth armazenados por SHA-256; senha scrypt.
- Código de autorização consumido atomicamente na primeira troca, inclusive troca inválida, impedindo reutilização concorrente.
- Modelos pesados instalados somente no worker; APIs não carregam PyTorch.
- Reconciliação preserva objetos órfãos e só promove metadados mediante SHA-256 correto. Limpeza destrutiva não é automática.
- Fotos próprias não foram fornecidas. Fixtures sintéticas serão identificadas como tal e não comprovarão desempenho em fotografias.
