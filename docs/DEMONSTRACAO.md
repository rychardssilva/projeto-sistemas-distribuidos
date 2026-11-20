# Demonstração do monitoramento ambiental

1. Mostrar serviços Docker, login central e perfis.
2. Explicar BME280: temperatura do ar, umidade relativa e pressão; nesta entrega as leituras são simuladas.
3. Para um cenário pronto, executar `docker compose run --rm simulator`: são 10 leituras na semana atual, em três estufas e horários variados. Se precisar mostrar o banco vazio antes, executar `python scripts/clear_measurements.py` e confirmar a limpeza. Dias futuros do cenário são fictícios.
4. Para associar uma foto de teste, copiar local e horário de uma leitura e identificar a reutilização no cenário. Para uma captura contemporânea, executar `docker compose run --rm simulator python -m simulator.run --realtime --site estufa-02 --count 10 --interval 10`, fotografar durante a execução e informar `estufa-02` e a data e hora real no seletor da tela.
5. Mostrar a medição associada, pressão em hPa e diferença temporal. Demonstrar também ausência de leitura compatível.
6. Mostrar detecções YOLO e texto OCR. A cena pode conter plantas, ferramentas, recipientes ou anotações; não exige etiqueta. Reconhecimento pode falhar.
7. Entrar como leitor e conferir ausência de ações de escrita.
8. Explicar armazenamento de objetos SeaweedFS compatível com S3, MongoDB temporal, OAuth, Nginx e processamento assíncrono.

As imagens licenciadas em datasets/photos podem demonstrar processamento, mas são reutilizadas e seu horário precisa ser identificado como cenário. Não afirmar que foram fotografadas no momento ou que comprovam precisão de campo.

9. Consultar uma data e um intervalo em **Consultar período**, mostrando as medições, fotos e identificações.
10. Mostrar JWT de 15 minutos e o cadastro público sem escolha de operador. Demonstrar concessão interna com set-role e a coleção Bruno.

Na avaliação final, usar as leituras reais do InfluxDB do professor e fotos próprias originais. A simulação serve para desenvolvimento; acesso externo, rssi, consulta direta/importação, regra temporal e credenciais S3 separadas permanecem nos pontos adiados do relatório.
