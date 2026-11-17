# Banco de usuários visível na pasta do projeto

O banco principal continua em `/data/auth.sqlite`, no volume Docker do serviço `auth`. O serviço publica um espelho em `.local/banco/auth.sqlite` e uma lista legível em `.local/banco/usuarios.html`, por meio de uma pasta montada no contêiner em `/espelho`.

Para visualizar os usuários, abra `usuarios.html` no navegador. A página mostra ID, nome, perfil, quantidade de contas e horário da última exportação em UTC. Não contém senhas, hashes ou tokens. Recarrega a cada 10 segundos. Para consultar todas as tabelas, abra o arquivo SQLite em um visualizador SQLite, preferencialmente em modo somente leitura.

Na tabela `users`, `id` é a chave primária UUID e `username` é único para o login. Sessões, códigos e tokens OAuth identificam a pessoa por esse ID. Na primeira atualização de uma instalação com o esquema antigo, as contas anteriores são removidas; execute `python scripts/bootstrap.py` para recriar `operador` e `leitor`, com as senhas privadas de `.local/credentials.txt`. A reinicialização ocorre apenas na troca do esquema, não em cada início do Docker. Novas contas podem ser criadas normalmente pela interface.

Se o banco já estava aberto antes da atualização que passou a preservar o arquivo, feche e reabra `.local/banco/auth.sqlite` uma vez. Certifique-se de não estar consultando um arquivo `auth-consulta-...sqlite`, um backup ou um banco dentro das pastas de teste: esses arquivos não são o espelho em uso. Execute `python -m scripts.mirror_check` com o ambiente preparado para verificar um cadastro real com conexão local aberta; o teste preserva uma conta com prefixo `teste.espelho`.

O serviço atualiza o espelho ao iniciar, após o preparo inicial e após cadastros bem-sucedidos. Uma rotina também repete a exportação a cada 10 segundos, cobrindo alterações administrativas e recuperando falhas temporárias de acesso à pasta. O arquivo SQLite completo contém informações privadas de autenticação; não compartilhe essa pasta. `.local/` já é ignorada pelo Git.

A sincronização é **Docker → pasta local**. Alterações feitas no espelho não são importadas e serão substituídas na próxima exportação. Para apagar usuários do sistema é necessário operar no banco principal, não no espelho. Não há dois bancos independentes recebendo gravações de usuários.

A cópia usa a API de backup do SQLite para atualizar o mesmo arquivo em uma transação, preservando as conexões abertas dos visualizadores. As exportações do processo são serializadas. No visualizador, atualize a consulta ou a tabela para recarregar as linhas; a atualização do arquivo não obriga um programa a redesenhar os resultados já exibidos.

Se o visualizador mantiver uma transação de leitura ou escrita aberta, a exportação SQLite pode ficar bloqueada. A tentativa tem limite de tempo e será repetida automaticamente. A página `usuarios.html` continua sendo gerada diretamente do banco principal e informa quando a cópia SQLite não pôde ser atualizada. Encerre a transação aberta no visualizador ou feche e reabra o banco. O cadastro principal continua funcionando.

Com Docker parado, a pasta mostra a última exportação. Esse espelho não substitui backup: exclusões no banco principal também aparecem nele na sincronização seguinte. O arquivo de sessões `auth.sqlite.sessions` não é espelhado.

Configuração: `AUTH_MIRROR_DIR=/espelho` no serviço auth e montagem `./.local/banco:/espelho` em `compose.yaml`. Sem a variável, o espelhamento fica desativado. A configuração atual usa um processo Gunicorn; não foi projetada para vários processos publicando o mesmo arquivo simultaneamente.
