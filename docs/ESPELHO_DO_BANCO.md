> Escopo atual: BME280 simulado, pressão em hPa e análise de cenas. Consulte [a especificação atual](MONITORAMENTO_AMBIENTAL.md). Critérios anteriores de etiquetas são históricos.

# Banco de usuários visível na pasta do projeto

O banco principal continua em `/data/auth.sqlite`, no volume Docker do serviço `auth`. O serviço publica um espelho em `.local/banco/auth.sqlite` e uma lista legível em `.local/banco/usuarios.html`, por meio de uma pasta montada no contêiner em `/espelho`.

Para visualizar os usuários, abra `usuarios.html` no navegador. A página mostra nome, perfil, quantidade de contas e horário da última exportação em UTC. Não contém senhas, hashes ou tokens. Recarrega a cada 10 segundos. Para consultar todas as tabelas, abra o arquivo SQLite em um visualizador SQLite, preferencialmente em modo somente leitura.

O serviço atualiza o espelho ao iniciar, após o preparo inicial e após cadastros bem-sucedidos. Uma rotina também repete a exportação a cada 10 segundos, cobrindo alterações administrativas e recuperando falhas temporárias de acesso à pasta. O arquivo SQLite completo contém informações privadas de autenticação; não compartilhe essa pasta. `.local/` já é ignorada pelo Git.

A sincronização é **Docker → pasta local**. Alterações feitas no espelho não são importadas e serão substituídas na próxima exportação. Para apagar usuários do sistema é necessário operar no banco principal, não no espelho. Não há dois bancos independentes recebendo gravações de usuários.

A cópia usa a API de backup do SQLite, com arquivo temporário e substituição do destino após conclusão. Não copia um arquivo de banco ativo diretamente. As exportações do processo são serializadas. Falhas são registradas no log e não apagam nem impedem o cadastro no banco principal; a rotina tenta novamente. Um visualizador que bloqueie o arquivo pode impedir a substituição: feche-o e aguarde a próxima tentativa.

Com Docker parado, a pasta mostra a última exportação. Esse espelho não substitui backup: exclusões no banco principal também aparecem nele na sincronização seguinte. O arquivo de sessões `auth.sqlite.sessions` não é espelhado.

Configuração: `AUTH_MIRROR_DIR=/espelho` no serviço auth e montagem `./.local/banco:/espelho` em `compose.yaml`. Sem a variável, o espelhamento fica desativado. A configuração atual usa um processo Gunicorn; não foi projetada para vários processos publicando o mesmo arquivo simultaneamente.
