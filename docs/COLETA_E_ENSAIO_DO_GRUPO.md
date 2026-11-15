# Coleta física e ensaio do grupo

O conjunto autorizado e as montagens digitais já permitem executar o fluxo. Esta etapa mede a leitura de etiquetas físicas no ambiente de vocês; não exige sensor real nem participação do Victor.

## Preparação

Abra `ETIQUETAS_PARA_IMPRIMIR.html` no navegador e imprima em A4 a 100%. Use dois vasos/recipientes, fita e celular. Evite pessoas, documentos e dados pessoais no enquadramento. Registre quem fotografou e a autorização de uso no trabalho.

## Doze capturas sugeridas

| Foto | Cena | Vaso informado | Estado esperado |
|---|---|---|---|
| 01 | VASO 01 frontal, luz difusa | 01 | corresponde |
| 02 | VASO 02 frontal, luz difusa | 02 | corresponde |
| 03 | VASO 01 inclinado, texto ainda legível | 01 | corresponde |
| 04 | VASO 02 mais distante, texto legível | 02 | corresponde |
| 05 | VASO 02 cadastrado como 01 | 01 | diverge |
| 06 | VASO 01 cadastrado como 02 | 02 | diverge |
| 07 | Dois números completamente visíveis na cena | 01 | ambíguo |
| 08 | Dois números completamente visíveis, outro ângulo | 02 | ambíguo |
| 09 | Etiqueta com número totalmente coberto | 01 | ilegível |
| 10 | Vaso sem etiqueta | 02 | ilegível |
| 11 | Mesa vazia, sem vaso/etiqueta | 01 | ilegível |
| 12 | Planta no chão, sem recipiente/etiqueta | 02 | ilegível |

Nos casos 03/04, anote a expectativa pela inspeção da foto antes de consultar o OCR. Se nem uma pessoa consegue ler o número, marque ilegível e explique. Não altere a expectativa depois para fazer o modelo acertar.

Use JPEG/PNG até 10 MiB e 20 MP. Se o celular produzir HEIC, exporte JPEG pelo próprio aparelho. Guarde as fotos em uma pasta local fora do Git até revisar privacidade e autoria.

## Horários e dados simulados

Para demonstração reproduzível, envie fotos reutilizadas com origem “Reutilizada para demonstração” e horário `2026-11-14T15:00:00-03:00`, explicando que esse é o relógio do cenário, não a captura original. As 120 medições do simulador atendem esse cenário.

Para exercitar captura contemporânea, rode `docker compose run --rm simulator python -m simulator.run --realtime --count 12 --interval 10 --vase 01`, fotografe durante a execução e informe o horário real com fuso. Nesse caso a medição continua sendo simulada, embora o horário corresponda ao instante da foto.

## Avaliação com manifesto próprio

Copie a estrutura de `datasets/photos/manifest.json` para a pasta das suas imagens, substituindo autor, arquivo, origem, licença/permissão, `kind`, `sha256`, vaso, horário e expectativas. Para fotos próprias, use `kind=own_photo` e `source=own_photo` quando o horário for o da captura; para relógio de cenário, use `source=reused_demo`. `expected_target_present` é true para vaso/planta em recipiente, false quando ausente e null se incerto. `expected_state` usa os quatro valores da tabela.

Obtenha o hash com `Get-FileHash -Algorithm SHA256 caminho\foto.jpg` e registre em letras minúsculas. Execute:

```powershell
.venv\Scripts\python -X utf8 -m scripts.evaluate_photos --manifest .local/fotos-grupo/manifest.json --output .local/fotos-grupo/resultados.json
```

Cada execução cria novas tarefas, preserva os erros do modelo e registra resultados separados por `kind`. Uma divergência de reconhecimento é medida; uma falha técnica termina o comando com erro.

## Ensaio de apresentação (10–15 minutos)

1. Mostrar `docker compose ps` e explicar a responsabilidade dos serviços.
2. Entrar como operador; explicar login central, consentimento e acesso às APIs.
3. Consultar uma leitura e identificar unidades, fuso e origem simulada.
4. Abrir uma foto real com detecção e uma falha de detecção no relatório fotográfico.
5. Abrir as quatro montagens; mostrar os estados OCR e a indicação de edição digital.
6. Explicar associação temporal e por que a foto não valida temperatura/umidade.
7. Entrar como leitor e demonstrar que não pode escrever.
8. Apresentar as evidências de falha/recuperação e backup. Não interromper serviços durante uma apresentação sem preparar esse passo.
9. Cada integrante explicar uma parte sem ler o código. Revisar autoria e regras de uso de IA com a disciplina.

O roteiro e os testes automatizados não comprovam que o grupo fez esse ensaio. Registrar data, participantes, máquina e observações somente após realizá-lo.
