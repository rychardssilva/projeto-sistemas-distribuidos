# Cadastro de usuários e telas de acesso

## Atualização: escolha de perfil

Por solicitação explícita posterior do usuário, o cadastro agora permite escolher `operador` ou `leitor`. O servidor valida essa lista e atribui os escopos predefinidos; não aceita escopos arbitrários. O redirecionamento segue o perfil escolhido. Qualquer pessoa com acesso ao cadastro local pode escolher operador e obter escrita nos dados compartilhados. As contas existentes não são alteradas. Esta decisão substitui a regra inicial de cadastro apenas para leitores descrita abaixo.

## Implementação inicial (histórico)

Alteração solicitada pelo usuário após a entrega inicial: disponibilizar cadastro pelo site, melhorar o login e traduzir comentários do código. Esta decisão substitui a restrição de cadastro público do plano original, preservado como documento histórico.

O serviço auth oferece GET/POST `/auth/register` pelo Nginx. O cadastro grava usuário normalizado em minúsculas, senha com hash scrypt e apenas os escopos de leitura. Não aceita permissões informadas pelo navegador. Dados do grupo continuam compartilhados; cadastro não cria uma área privada por usuário. As contas de operador existentes são preservadas; promoção de contas não faz parte desta tela.

Nomes: 3–32 caracteres ASCII, começando por letra ou número, com ponto, hífen e sublinhado permitidos depois. Senhas: 12–128 caracteres, com confirmação. Duplicidade é impedida pela chave primária SQLite, inclusive em concorrência. Há CSRF e limite persistente de cinco tentativas de cadastro por minuto por endereço observado pelo auth. Como o acesso passa pelo proxy local, usuários podem compartilhar esse limite. Login tem limite separado de dez tentativas por minuto.

Após o cadastro, um novo fluxo OAuth de leitura começa, com confirmação de sucesso e login. Não há autenticação automática nem concessão de escrita. A rota já existente `/login?profile=reader` atende qualquer conta de leitura, não apenas o usuário de demonstração `leitor`.

Login, cadastro, consentimento e saída usam um template responsivo compartilhado, com rótulos explícitos, foco visível, mensagens acessíveis e ilustração SVG própria. Não há fontes, imagens ou scripts externos. As fotos e os dados existentes não são removidos.

Comentários e docstrings do código próprio foram traduzidos para português. Identificadores, contratos, nomes de bibliotecas, fontes originais e evidências históricas foram preservados.

Validação: testes locais em `tests/test_auth.py`, integração existente em `scripts.smoke` e fluxo de navegador em `scripts.registration_browser_test`. Evidências da execução ficam em `docs/evidencias/cadastro/`.
