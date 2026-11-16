# Revisão geral do monitoramento ambiental

Revisão de 16/11/2026, após a mudança para BME280 simulado e análise de cenas.

## Problemas encontrados e corrigidos

- Testes de API, recuperação, falhas e ciclo de versões ainda enviavam o contrato antigo sem pressão. Foram adaptados para local monitorado e pressão em hPa; testes de valores numéricos extremos agora também cobrem pressão.
- O controle negativo da avaliação alterava um campo de etiquetas que já não era consultado. Agora altera a expectativa do OCR genérico e comprova, com inferência real bem-sucedida, que a avaliação retorna erro quando a expectativa é propositalmente incorreta.
- O gerador de relatório fotográfico repetia conclusões e métricas antigas como se fossem atuais. Agora deriva o conteúdo dos resultados persistidos, identifica a versão e não afirma precisão de texto sem anotação prévia.
- O teste de navegador das fotos esperava um título de etiqueta removido. Agora verifica a seção de texto da cena.
- A auditoria falhava ao ler documentos ausentes na pasta local, ainda presentes no índice Git. Agora audita o conteúdo do índice, correspondente aos arquivos que serão versionados.
- Links para documentos removidos localmente agora apontam para suas versões históricas no GitHub. As exclusões locais foram preservadas.
- A suíte geral voltou a incluir as verificações de falhas e recuperação adaptadas. O registro de backup/restauração agora fica na pasta da revisão atual.
- Corrigidos caracteres de acentuação corrompidos no resumo da documentação ambiental.

## Verificações executadas

| Verificação | Resultado |
|---|---|
| Testes locais | 40 aprovados; avisos de depreciação da Authlib |
| API ambiental | 7 verificações aprovadas |
| Fluxo principal | 19 verificações aprovadas |
| API: entradas extremas, concorrência, imagens e tempo | 44 verificações aprovadas |
| Banco temporal, ausência de duplicatas e S3 privado | Aprovados |
| Falhas de autenticação, armazenamento e reinício | 10 verificações aprovadas |
| Recuperação de escrita, reconciliação e queda do worker | 5 verificações aprovadas |
| Troca de versão e indisponibilidade temporária de mídia | 5 verificações aprovadas |
| Fotos preservadas durante queda de APIs | 4 verificações aprovadas |
| Cadastro de leitor e operador | Ambos verificados no Edge |
| Espelho local dos usuários | Nova conta encontrada em SQLite e HTML |
| Avaliação fotográfica | 16/16 tarefas técnicas concluídas na versão genérica |
| Navegador fotográfico | 16 detalhes, origem editada e apresentação móvel verificados |
| Avaliação com expectativa incorreta | Falha esperada confirmada, sem ocultar o resultado real |
| Sintaxe e contrato | Python, templates Jinja e JSON verificados |
| Auditoria do conteúdo versionado | Sem segredos locais conhecidos ou artefatos proibidos |
| Backup e restauração em volumes separados | Contagens e hashes conferidos; origem preservada |

Evidências: `evidencias/revisao-ambiental/`, `evidencias/pytest.txt`, `evidencias/api-edges.json`, `evidencias/photo-evaluation.json` e `evidencias/fotos/`. As contas e os registros criados pelos testes foram preservados e identificados como testes.

A restauração conferiu 392 leituras, 392 controles de ingestão, o local monitorado e os dois registros históricos de vasos, 92 metadados de imagens e 93 tarefas. Os objetos S3 tiveram hashes verificados. O ambiente de restauração foi parado e o principal retomado. O backup privado permanece fora do Git.

## Limites da conclusão

A revisão valida os cenários executados, não garante ausência absoluta de defeitos. O BME280 continua simulado. A precisão do modelo depende da cena: as fotos originais ainda apresentam duas falhas de detecção entre sete positivos anotados. Os estados antigos de etiqueta não medem precisão de OCR genérico. Não foi inventada validação física ou ensaio humano.
