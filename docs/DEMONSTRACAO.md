# Demonstração do monitoramento ambiental

1. Mostrar serviços Docker, login central e perfis.
2. Explicar BME280: temperatura do ar, umidade relativa e pressão; nesta entrega as leituras são simuladas.
3. Gerar leituras em tempo real com `docker compose run --rm simulator python -m simulator.run --realtime --site estufa-01 --count 12 --interval 10`.
4. Fotografar o ambiente durante a execução e enviar como operador, informando `estufa-01`, origem e horário de captura com fuso.
5. Mostrar a medição associada, pressão em hPa e diferença temporal. Demonstrar também ausência de leitura compatível.
6. Mostrar detecções YOLO e texto OCR. A cena pode conter plantas, ferramentas, recipientes ou anotações; não exige etiqueta. Reconhecimento pode falhar.
7. Entrar como leitor e conferir ausência de ações de escrita.
8. Explicar armazenamento de objetos SeaweedFS compatível com S3, MongoDB temporal, OAuth, Nginx e processamento assíncrono.

As imagens licenciadas em datasets/photos podem demonstrar processamento, mas são reutilizadas e seu horário precisa ser identificado como cenário. Não afirmar que foram fotografadas no momento ou que comprovam precisão de campo.
