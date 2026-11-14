# Roteiro de demonstração

1. Inicie conforme README e execute `python scripts/bootstrap.py`. Mostre `docker compose ps`: processos separados e somente Nginx publica uma porta no loopback.
2. Rode `docker compose run --rm simulator`. Explique os dois vasos, seed 42, temperatura/umidade relativa simuladas e relógio do cenário. Repetir mantém as mesmas 120 leituras desse simulador.
3. Entre como operador com a senha do arquivo local `.local/credentials.txt`. Observe login central e consentimento. Consulte medições por vaso/intervalo.
4. Envie `datasets/demo/fixture-01.png` como fixture sintética, VASO 01, `2026-11-14T15:00:00-03:00`. Aguarde análise e atualize. Mostre medição associada, delta, OCR e estado corresponde.
5. Envie fixture-02 para demonstrar diverge; fixture-03 sem texto e fixture-04 com duas etiquetas. São testes sintéticos explicitamente identificados.
6. Abra a fotografia real `real-plant-cc0.jpg` e explique sua origem/autoria no manifesto. A inferência real pode não detectar vaso; isso é resultado válido e limitação do modelo, não sucesso fictício.
7. Saia pelo web e confirme logout no auth. Entre como leitor; ações de escrita não aparecem e a API também nega escrita.
8. Execute a matriz de falhas apenas com aviso de que haverá indisponibilidade local: `.venv\Scripts\python -X utf8 -m scripts.failure_tests`. Mostre os resultados em docs/evidencias/failures.json.
9. Demonstre backup e a evidência de restauração em novos volumes. Não apague os volumes originais.

Se o modelo não reconhecer uma etiqueta, mostre o OCR real e a imagem; não edite resultado para parecer correto. Sem internet, use os pesos e imagens previamente preparados. Se um serviço falhar, abra logs e explique estado pendente/failed; não substitua a integração por resposta fixa.

Antes da avaliação final, acrescente pelo menos 12 fotos próprias ou autorizadas com etiquetas físicas e manifesto de expectativas. As 12 fixtures atuais não medem precisão em fotos reais. O prazo, integrantes e regras formais de entrega do professor não foram informados.
