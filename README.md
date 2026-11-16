# Vasos — Sistemas Distribuídos

**Primeira vez com o projeto? Comece pelo [LEIA-ME — instalação e uso passo a passo](LEIA-ME.md).**

Para entender quais arquivos fazem parte da execução e quais são auxiliares, veja [Arquivos e funcionamento](docs/ARQUIVOS_E_FUNCIONAMENTO.md).

**Visualizar usuários:** abra `.local/banco/usuarios.html` no navegador. O serviço auth mantém a lista e um espelho SQLite local atualizados automaticamente. Veja [como funciona o espelho](docs/ESPELHO_DO_BANCO.md).

Aplicação acadêmica local com cinco serviços Python/Flask, OAuth 2.0/Authlib, MongoDB time series, fotografias privadas em SeaweedFS S3, YOLO11n/Tesseract e Nginx. Sensores simulados, sem hardware ou dependência do Victor.

**Estado:** fluxo principal executado com integrações reais. Entregues e avaliadas **12 fotografias autorizadas + 4 adaptações por IA**, além das fixtures anteriores. Veja [resultados, erros e links para abrir cada foto](docs/AVALIACAO_FOTOGRAFICA.md). Etiquetas físicas e revisão/ensaio humano ainda precisam de validação; montagens digitais não substituem essa etapa. Consulte o [relatório de cumprimento](docs/RELATORIO_FINAL_DE_CUMPRIMENTO.md).

Repositório privado: https://github.com/rychardssilva/projeto-sistemas-distribuidos. Sem implantação na internet.

**Cadastro disponível:** use “Criar conta” na página inicial ou no login. No cadastro, escolha operador (consulta e escrita) ou leitor (consulta). Entre pelo botão correspondente ao perfil escolhido. Nomes têm 3–32 caracteres e senhas 12–128 caracteres, com confirmação. A conta `operador` existente mantém as operações de escrita. Veja a [decisão de cadastro e telas de acesso](docs/decisions/002-cadastro.md).

## Iniciar

Pré-requisitos: Docker Desktop em modo Linux com Compose; Python 3.12 para os scripts do host. Git e GitHub CLI são necessários apenas para versionamento. Mecanismo OCR, idiomas e bibliotecas dos serviços são instalados nos contêineres.

```powershell
python scripts/configure.py
docker compose build
docker compose up -d mongodb seaweedfs auth measurements media analysis web nginx
python scripts/bootstrap.py
docker compose run --rm --no-deps analysis-worker python -m scripts.prepare_model
docker compose up -d analysis-worker
docker compose run --rm simulator
```

Abra **http://127.0.0.1:8080**. As senhas de demonstração estão apenas no arquivo local ignorado `.local/credentials.txt`. Escolha “Entrar como operador” para `operador` ou “Acesso de leitura” para `leitor`. Não compartilhe `.env`, `.local` ou backups.

As 120 leituras do cenário começam em **14/11/2026 às 15:00:00 −03:00**, com dois vasos a cada dez segundos. Use esse relógio ao reutilizar fotos de demonstração; informe `reused_demo` ou `synthetic_fixture` como origem. Fotografias reais próprias usam seu horário de captura com fuso.

```powershell
docker compose stop
docker compose start
docker compose logs --tail 100 analysis-worker
```

Parar preserva dados. Não use `docker compose down -v` no fluxo normal.

## Verificar e recuperar

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python scripts/test_local.py
.venv\Scripts\python -X utf8 -m scripts.smoke
.venv\Scripts\python -X utf8 -m scripts.evaluate
.venv\Scripts\python -X utf8 -m scripts.backup backup
```

O backup pausa os escritores e retoma os serviços. Restaure somente em um projeto novo, conforme o guia; não sobrescreva a única cópia dos dados.

- [Guia completo de dependências e execução](docs/DEPENDENCIAS_E_EXECUCAO.md)
- [Relatório final de cumprimento](docs/RELATORIO_FINAL_DE_CUMPRIMENTO.md)
- [Arquitetura](docs/ARQUITETURA.md), [API](docs/API.md) e [OpenAPI](docs/openapi.json)
- [Testes e evidências](docs/TESTES.md), [roteiro de demonstração](docs/DEMONSTRACAO.md)
- [Fontes e licenças](docs/FONTES.md), [avisos de autoria](NOTICE.md)
- [Avaliação fotográfica](docs/AVALIACAO_FOTOGRAFICA.md), [coleta e ensaio do grupo](docs/COLETA_E_ENSAIO_DO_GRUPO.md), [etiquetas para imprimir](docs/ETIQUETAS_PARA_IMPRIMIR.html)

Código próprio sob AGPL-3.0-or-later. Dependências e pesos mantêm suas respectivas licenças. O código foi desenvolvido com auxílio de OpenAI Codex e requer revisão humana para a entrega acadêmica.
