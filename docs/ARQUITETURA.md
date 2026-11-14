# Arquitetura

```mermaid
flowchart LR
    B[Navegador] --> N[Nginx · 127.0.0.1:8080]
    N --> W[web · Flask/Jinja]
    N --> A[auth · Authlib]
    N --> M[measurements]
    N --> F[media]
    N --> Q[analysis API]
    W --> A
    W --> M
    W --> F
    W --> Q
    M --> A
    F --> A
    Q --> A
    Q --> F
    S[simulador] --> A
    S --> M
    K[worker YOLO + OCR] --> A
    K --> F
    M --> D[(Mongo · measurements)]
    F --> E[(Mongo · media)]
    Q --> J[(Mongo · analysis)]
    K --> J
    F --> O[(SeaweedFS S3)]
    A --> X[(SQLite auth)]
    W --> Y[(SQLite sessões web)]
```

MongoDB é uma instância com três bancos e usuários distintos; desenho acima representa propriedade lógica. API e worker de análise pertencem ao mesmo serviço e compartilham seu banco. Nenhuma API recebe credencial root do MongoDB em operação normal. Somente scripts administrativos de backup usam root dentro do contêiner MongoDB.

Auth autentica usuário, solicita consentimento e concede escopos. OAuth não é apresentado como OIDC. Authorization Code com PKCE S256: state/verifier server-side, código por 60 segundos de uso único, token opaco de 15 minutos armazenado como hash no auth. Simulador e worker usam Client Credentials. Introspecção autenticada por cliente específico, sem cache; falha retorna 503 com acesso negado. Recursos e escopos verificados por cada API.

Web armazena tokens em SQLite privado, cookies contêm somente identificadores aleatórios. Login regenera sessão. CSRF nos formulários, limite persistente de tentativas, cookies HttpOnly/SameSite=Lax. HTTP permitido apenas no loopback. Publicação remota exigiria HTTPS e revisão de configuração; não faz parte desta entrega.

Foto: estados uploading/ready/failed; só ready após gravar S3 e confirmar Mongo. Upload idempotente. Análise: queued/running/succeeded/failed; leases de 45 segundos renovados a cada 10, identificador de posse, máximo de três tentativas. Tokens de usuário nunca são gravados na tarefa. Foto pronta pode coexistir com análise pendente: consistência eventual explícita.

Medições são imutáveis. Ingestão usa registro único em coleção comum e mutex em um processo; recuperação procura measurement_id antes de repetir escrita. Não há índice único na coleção temporal nem garantia universal de exactly-once. Não aumentar processos/réplicas sem reprojetar esse controle.

Correlação prioriza capture_id do mesmo vaso, preservando alerta se delta exceder a janela. Sem ID compartilhado, procura mais próxima em cinco segundos inclusivos; empate favorece anterior e depois menor measurement_id. UTC no armazenamento, São Paulo na apresentação. OCR não altera vaso e não mede temperatura ou saúde da planta.

A topologia demonstra distribuição entre processos com comunicação HTTP, não alta disponibilidade do host. Nginx e auth são dependências centrais. Não há transação distribuída entre S3 e MongoDB.
