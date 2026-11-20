# Verificar o projeto

Prepare a `.venv` conforme o LEIA-ME. Os testes atuais cobrem login e perfis, API ambiental, uploads, associação temporal, dados antigos, OCR/YOLO, simulador e espelho local. As três imagens sintéticas necessárias ficam em tests/fixtures; fotos opcionais ficam em datasets/photos com suas atribuições.

## Verificação rápida

```powershell
.venv\Scripts\python -X utf8 -m scripts.test_local
.venv\Scripts\python -X utf8 -m scripts.smoke
```

O primeiro testa regras locais; o segundo usa o sistema real e cria registros de teste. Docker e modelo precisam estar preparados para as verificações de integração.

## Revisão completa

```powershell
.venv\Scripts\python -X utf8 -m scripts.review_suite
```

Essa revisão interrompe e retoma temporariamente serviços para verificar falhas e recuperação. Não execute durante uma apresentação. Os dados e registros de teste são preservados. Para escolher partes, use `--suites`, por exemplo `--suites environment_check legacy_check mirror_check`.

Logs, capturas e resultados são gravados em `.local/verificacoes`, sem acumular documentos no Git. `--output` do review_suite permite escolher outra pasta. O script `audit` confere os arquivos preparados no Git antes do envio.

Para avaliar as fotos autorizadas: `python -m scripts.evaluate_photos` com o ambiente preparado. Cada rodada cria tarefas novas, registra os erros do modelo e salva o relatório localmente. Isso não é validação do hardware ou precisão de campo.

Os relatórios históricos de revisões continuam no histórico do Git; a pasta atual contém apenas as instruções e testes mantidos.

## Verificação dos requisitos atualizados

A suíte inclui JWT adulterado e sem assinatura, revogação após mudança de perfil, bloqueio de cadastro com escrita, data EXIF, ausência de metadados em foto própria, OCR somente em objetos-alvo, coordenadas dos recortes e limites inclusivos do período. A coleção `bruno/` usa o ambiente privado gerado por `python -m scripts.bruno_env`; o LEIA-ME descreve a execução pelo Bruno CLI 4.3.0. O relatório técnico referencia os diagramas UML e os pontos explicitamente adiados.
