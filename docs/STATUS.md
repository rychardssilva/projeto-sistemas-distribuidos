# Estado e ponto de retomada

14/11/2026. **Sistema funcional localmente; aceitação acadêmica parcial.** Plano v4 preservado. Não declarar cumprimento integral enquanto faltarem as fotografias físicas e a revisão/ensaio humano.

- OAuth real, APIs Flask, MongoDB temporal, S3 privado, simulador, YOLO11n/Tesseract, interface e Nginx executados.
- Rodadas de testes e contagens atuais: TESTES.md, REVISAO_02.md e `evidencias/revisao-02/summary.json`. A entrega inicial tinha 19 testes locais e 19 casos de API; as revisões ampliaram a cobertura.
- 120 leituras do cenário, idempotência e concorrência verificadas; testes adicionais têm sensores/chaves próprios.
- 12 fixtures sintéticas: 12/12 estados OCR esperados. Uma foto real CC0: processamento real, sem detecção YOLO acima do limiar. Não é precisão fotográfica de campo.
- Backup consistente restaurado em novos volumes; contagens e hashes conferidos. Volumes originais preservados.
- Interface validada no Edge desktop/móvel. Clone privado com volumes novos passou com backend sem saída externa, usando imagens/pesos preparados.
- Repositório privado: https://github.com/rychardssilva/projeto-sistemas-distribuidos. main e branches de sprint enviadas; sem force push ou publicação externa.

## Retomada exata

Segunda revisão: [REVISAO_02.md](REVISAO_02.md). APIs corrigidas para inteiros e paginação extremos; revisão completa repetida e avaliação forçada em tarefas novas. As pendências humanas/fotográficas abaixo não foram substituídas por testes sintéticos.

Revisão adicional: consulte [REVISAO_E_CORRECOES.md](REVISAO_E_CORRECOES.md) e `evidencias/revisao/summary.json`. Foram corrigidas validações de identificadores/datas, JPEG truncado, limite de capture_id e disponibilidade parcial no detalhe da foto. As pendências de aceitação abaixo continuam válidas.

1. Ler RELATORIO_FINAL_DE_CUMPRIMENTO.md e MATRIZ_TAREFAS.md; preservar serviços já validados.
2. Reunir 12 fotos próprias/autorizadas com etiquetas físicas, expectativas e autoria. Manter as fixtures como testes sintéticos.
3. Executar avaliação fotográfica e registrar erros, limiar e tempos; revisar a interface nos estados relevantes com o grupo.
4. Revisar código/fontes/licenças e ensaiar apresentação na máquina definitiva. Confirmar regras acadêmicas e atribuição de IA.
5. Somente após os critérios restantes, considerar tag v1.0.0. Ela não foi criada nesta execução.

Operação: `docker compose up -d --no-build`; acesso http://127.0.0.1:8080; credenciais somente em `.local/credentials.txt`. Parar com `docker compose stop`; não apagar volumes como rotina.

Backups em `backups/` e clones em `.local/`, ambos ignorados. Projetos de restauração/reprodução foram parados e seus volumes preservados. O principal foi retomado. Registros em docs/sprints, evidências em docs/evidencias e guia em DEPENDENCIAS_E_EXECUCAO.md.
