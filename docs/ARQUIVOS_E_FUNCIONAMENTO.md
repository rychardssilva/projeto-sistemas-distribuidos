> Escopo atual: BME280 simulado, pressão em hPa e análise de cenas. Consulte [a especificação atual](MONITORAMENTO_AMBIENTAL.md). Critérios anteriores de etiquetas são históricos.

# Quais arquivos são necessários para funcionar?

Esta revisão distingue execução, preparação, manutenção e evidências. Um arquivo que não participa de cada acesso ao site pode continuar importante para reinstalar, testar ou recuperar dados. Nenhum arquivo foi removido nesta revisão.

## Núcleo: manter

- `services/`: autenticação, interface, medições, mídia e análise, incluindo templates.
- `common/`: regras, sessões e comunicação compartilhadas pelos serviços.
- `infra/`: configuração do Nginx, MongoDB e SeaweedFS.
- `compose.yaml`, `Dockerfile`, arquivos `requirements*.lock`, `requirements.txt`: construção e execução dos ambientes. O Dockerfile também copia `tests/`, `scripts/` e `simulator/`; apagar essas pastas pode quebrar o próximo build mesmo sem afetar contêineres já existentes.
- `.env` e `.local/s3.json`: configuração privada local necessária. Não publicar. `.env.example` é o modelo para uma instalação nova.
- Volumes Docker: contas, medições, fotografias e modelos. Não são descartáveis como arquivos de documentação.

## Preparação e manutenção: manter disponíveis

| Arquivo | Quando é usado |
|---|---|
| `scripts/configure.py` | Gera configuração e credenciais em uma instalação nova. |
| `scripts/bootstrap.py` | Prepara usuários, vasos e estruturas iniciais. |
| `scripts/prepare_model.py` | Prepara os pesos do detector. |
| `simulator/` | Alimenta o sistema com medições simuladas. |
| `scripts/backup.py` e `scripts/object_backup.py` | Backup e restauração; o primeiro chama o segundo. |

Eles não precisam ser executados em cada acesso ao site, mas não são inúteis.

## Auxiliares que não atendem às requisições do site

| Arquivos | Finalidade | Efeito de não executar |
|---|---|---|
| `scripts/report_matrix.py` | Gera a matriz de cumprimento das tarefas. | Não afeta login, fotos ou análises. |
| `scripts/inventory.py` | Registra versões e licenças instaladas. | Não afeta a operação; perde-se atualização do inventário. |
| `scripts/photo_report.py` | Gera relatório a partir de resultados existentes. | Não afeta as análises já gravadas. |
| `scripts/audit.py` | Confere segredos e artefatos no conteúdo versionado. | Não afeta o site; é uma verificação antes de compartilhar código. |
| `scripts/demo_dataset.py`, `fetch_photo.py`, `prepare_photo_dataset.py`, `finalize_photo_dataset.py` | Preparam imagens e metadados de teste. | Não precisam rodar se o material já está pronto. |
| `scripts/evaluate.py`, `evaluate_photos.py`, `real_photo_test.py`, `photo_thresholds.py` | Executam avaliações do reconhecimento. | É possível usar a interface sem executar essas avaliações. |
| `scripts/test_local.py`, `smoke.py`, `api_edges.py`, `browser_test.py`, `registration_browser_test.py`, `photo_demo_test.py` | Testes locais, de integração e navegador. | O site continua funcionando, mas deixa de ser verificado automaticamente. |
| `scripts/failure_tests.py`, `recovery_tests.py`, `pipeline_lifecycle.py`, `internal_checks.py`, `ui_failures.py`, `evaluation_failure_test.py` | Verificação de falhas, recuperação, permissões e processamento. | Não são necessários no uso cotidiano. |
| `scripts/review_suite.py`, `backup_roundtrip_test.py`, `offline_reproduction.py` | Orquestram revisões e testes de recuperação/reprodução. | Não são comandos de inicialização do site. |
| `tests/`, `docs/evidencias/`, relatórios e planos `.md` | Testes, documentação e comprovação acadêmica. | Não são lidos para atender páginas, mas ajudam na manutenção e entrega. |
| `datasets/` | Conjuntos de teste e suas atribuições. | Não é necessário para analisar uma foto enviada pelo usuário; é necessário para reproduzir as avaliações. |

## Dependências entre auxiliares

Não remova um script isolado apenas porque ele não é usado pela tela. `evaluate_photos.py` importa `evaluate.py` e `smoke.py`; vários testes também usam essas funções. `review_suite.py` chama outros scripts. `backup.py` precisa de `object_backup.py` dentro da imagem Docker.

Os auxiliares podem ser separados em uma futura organização do repositório, mas isso exige ajustar imports, Dockerfile e comandos documentados. A versão atual foi mantida para preservar a reprodução dos testes.

## O que realmente costuma ocupar espaço

Markdown e scripts pequenos não costumam ser o principal consumo. Imagens e cache Docker, volumes, backups, cópias de teste em `.local/`, pesos e `.venv` são candidatos maiores. `.local/` também guarda configuração necessária: não deve ser apagada por inteiro. Backups e volumes precisam ser avaliados antes de qualquer exclusão.

Para uma pasta de entrega mais fácil de entender, comece por `LEIA-ME.md`. Para reduzir a instalação, seria necessário criar e validar um pacote mínimo específico; copiar só `services/` não basta.
