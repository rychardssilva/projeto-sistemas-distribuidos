# Relatório técnico do Observatório Ambiental

O Observatório Ambiental relaciona fotografias e medições ambientais por local e instante de captura. A aplicação usa microsserviços Python, autenticação OAuth com tokens JWT, armazenamento de objetos e processamento assíncrono de imagens. Esta versão acompanha o planejamento da turma de 17 de novembro de 2026, com a atualização de 29/11: coleta da VPS para InfluxDB próprio, janela temporal de dez minutos e acessos S3 separados.

## Objetivo e cenário de uso

O cliente consulta uma data ou um período para visualizar medições, fotos e resultados de identificação. A administração do grupo envia fotografias originais. O sistema extrai a data da câmera, armazena a imagem e agenda o processamento. YOLOv8n procura copos, vasos e vasos com planta; Tesseract prioriza os recortes desses objetos e tenta leitura geral da imagem quando os recortes não produzem texto legível.

As leituras reais são armazenadas em nosso InfluxDB 2. A VPS/sensor pode enviar JSON HTTP, publicar em um broker MQTT que nosso programa assina ou escrever no nosso bucket de entrada. Os nomes dos campos, unidade e identificação são configuráveis; sem local/sensor informado, são usados os padrões da demonstração. Consultar um InfluxDB remoto continua como alternativa: nesse caso, `horticultura` é o bucket inicialmente escolhido. A pressão em Pa é convertida para hPa uma vez. O transporte e o acesso efetivos ainda dependem do professor. A simulação não substitui dados reais na avaliação. Veja [Conectar o sensor](CONEXAO_SENSOR.md).

## Arquitetura e tecnologias

Os serviços próprios são escritos em Python com Flask e executados por Gunicorn. Nginx é a entrada HTTP pública da instalação local. Docker Compose organiza rede, serviços e volumes persistentes.

| Componente | Responsabilidade |
|---|---|
| Web | Formulários, sessão, dashboard, consulta por período e configuração do Drive. |
| Importador Drive | Busca originais da pasta configurada e envia pelas APIs OAuth, com deduplicação e retomada. |
| Auth | Cadastro, login, OAuth, emissão e introspecção dos JWT, revogação e perfis. |
| Medições | Ingestão autorizada, séries temporais e associação com fotografias. |
| Fotos | Validação de imagens, leitura EXIF, metadados e armazenamento S3 privado. |
| Análises | Trabalhos assíncronos, estados, tentativas e histórico de resultados. |
| Worker | YOLOv8n pré-treinado e Tesseract 5.5.4 nas regiões dos objetos-alvo. |
| Simulador | Cenário de dez leituras semanais ou envio em tempo real para desenvolvimento. |
| Coletor InfluxDB | Consulta a VPS e grava no InfluxDB próprio; a API de medições consulta o banco local. |

InfluxDB 2 OSS guarda séries temporais; MongoDB guarda metadados das fotos, trabalhos, resultados e Drive, em bancos lógicos separados por serviço. SQLite guarda usuários, clientes OAuth e sessões. SeaweedFS guarda os arquivos das fotos. PostgreSQL não é necessário para esta implementação: sua adoção no planejamento recebido era uma escolha de outro grupo.

Os diagramas UML estão em [UML.puml](UML.puml), com versões renderizadas de [casos de uso](casos_de_uso.svg), [componentes](componentes.svg) e [sequência de fotografia](sequencia_fotografia.svg).

Os diagramas UML incluem HTTP, MQTT e escrita direta no bucket local, além da consulta remota opcional. O [diagrama das leituras](INFLUXDB.md) resume esses caminhos; o recebimento direto não exige banco na VPS.

## Autenticação e autorização

O serviço Auth implementa OAuth 2.0 com Authlib. Pessoas usam Authorization Code com PKCE S256. Simulador, worker e importador do Drive usam Client Credentials, cada um com seus escopos. O antigo coletor de importação foi aposentado e seus tokens são revogados na preparação.

O access token é um JWT assinado com HS256. Contém identificador do usuário ou aplicação, emissor, audiência, papel, escopos, instante de emissão, início de validade, expiração e identificador único. A validade é de 900 segundos. A assinatura impede alterar as permissões sem invalidar o token; o conteúdo não é criptografado e não contém senhas.

As APIs consultam o Auth internamente. Ele verifica assinatura, algoritmo permitido, emissor, audiência, validade e registro de revogação. A chave de assinatura permanece no Auth, e os demais serviços não precisam recebê-la. Tokens expirados, adulterados ou revogados não liberam operações. A indisponibilidade do Auth também não libera acesso.

O cadastro público cria somente leitores, equivalentes aos clientes de consulta. A conta inicial `operador` representa a administração do grupo. Outros acessos de escrita podem ser concedidos por operadores na página **Usuários** ou pelo comando interno `set-role`, que exige acesso ao ambiente Docker. A página também permite rebaixar outras contas para leitor, sem exibir senhas e sem permitir alterar o próprio perfil. Alterar o perfil revoga os tokens da conta. Não existe promoção pública de privilégios.

Usuários possuem UUID como chave primária, nome de login único e senha armazenada como hash scrypt. Na atualização da política, as contas são preservadas; operadores que vinham do antigo cadastro público retornam à leitura, exceto a conta inicial do grupo. Autorizações concedidas posteriormente pela interface ou pelo comando interno são preservadas.

## Fotografias e processamento

A API valida JPEG/PNG, tamanho máximo de 10 MiB, limite de 20 megapixels e decodificação do arquivo. Para uma foto própria, exige `DateTimeOriginal` nos metadados EXIF. Quando disponível, utiliza o deslocamento registrado pela câmera; quando ausente, interpreta a hora no contexto local do Rio de Janeiro. A data de envio nunca é usada como substituta da captura.

Fotos próprias sem data EXIF são recusadas com orientação para usar o arquivo original da câmera. Imagens identificadas como cenário de teste podem receber um horário manual quando não têm EXIF. Essa exceção mantém os testes de desenvolvimento e fica registrada como `manual_scenario`; não se apresenta como uma captura real.

O original é guardado no SeaweedFS, enquanto MongoDB recebe identificador, local, data de captura, origem, integridade e estado. O envio cria um trabalho de análise. O worker reserva o trabalho, obtém a foto de forma autorizada e executa o modelo YOLOv8n sem treinamento adicional.

Somente as classes COCO `cup`, `vase` e `potted plant` são mantidas. Se nenhuma for detectada, o OCR não é chamado. Quando existem objetos-alvo, seus recortes passam por Tesseract 5.5.4 em português e inglês. As posições das palavras são convertidas de volta às coordenadas da imagem original. O resultado informa se o OCR foi executado e quantas regiões foram processadas.

As palavras com baixa confiança não aparecem para o cliente. Sem texto elegível, a seção de texto fica oculta. Detecção e OCR podem errar; o sistema não diagnostica doenças, não estima temperatura por fotografia e não transforma textos em medições de sensor.

## Consulta por período e associação

A rota Web `/consulta` reúne medições, fotografias, associação temporal e os resultados mais recentes. O cliente escolhe datas em calendários simples. O filtro inclui todo o último dia e se aplica ao instante de captura, não ao envio. As páginas individuais de medições e fotografias também oferecem filtros de período e local.

A associação seleciona a leitura mais próxima do mesmo local em até dez minutos antes ou depois da captura, incluindo os extremos. Empates favorecem a leitura anterior. Identificadores compartilhados só têm prioridade dentro da janela. A cadência é definida no PDF; o algoritmo é uma decisão do projeto.

A API consulta o InfluxDB local por período. Um coletor consulta a VPS a cada 30 segundos e persiste leituras com identidade estável, retomada e sobreposição de uma hora. Falhas não substituem dados reais por simulação. O simulador continua disponível para desenvolvimento, usando o mesmo InfluxDB local. SeaweedFS usa credenciais distintas de leitura e escrita, além de uma credencial administrativa para preparação.

## Verificação e demonstração

Os testes locais verificam login, PKCE, JWT adulterado, expiração, revogação, restrição do cadastro, promoção interna, metadados EXIF, OCR condicionado, coordenadas dos recortes, intervalos de datas e regras de correlação. A integração exercita Docker, Nginx, bancos, arquivos S3 e o processamento real do worker.

A última reexecução da revisão geral de 29/11 passou em 153 testes locais na rodada completa, 13 suítes de integração e 13 testes no Bruno, sem falhas novas. Foram verificados reinício do InfluxDB, recuperação do worker encerrado, navegador, cadastro, espelho e exclusão completa de uma foto temporária pela API. A correção de perspectiva foi exercitada com OpenCV real em 131 losangos. A restauração em volumes separados preservou contagens e hashes dos arquivos de fotos. A coleta e o remapeamento de locais foram exercitados com InfluxDB real em bucket temporário, sem depender da VPS. Resultados e limites do OCR estão em [TESTES.md](TESTES.md).

A coleção [Bruno](../bruno/bruno.json) cobre autenticação obrigatória, uso de JWT, consulta pelo leitor, bloqueio de escrita e exclusão, isolamento de tokens de aplicação, introspecção interna e validação de período. `python -m scripts.bruno_env` gera um ambiente privado com tokens de curta duração; esses tokens não fazem parte do repositório.

Procedimentos de instalação, manutenção e concessão de perfil estão em [LEIA-ME.md](../LEIA-ME.md). A demonstração está em [DEMONSTRACAO.md](DEMONSTRACAO.md), e as fontes de terceiros estão em [FONTES.md](FONTES.md).

## Pontos mantidos para depois

- Endereço, organização, token de leitura e identificação real dos locais e sensores no InfluxDB.
- Confirmação da estrutura completa dos dados e da necessidade de exibir `rssi`.

A instalação atual usa um único computador, sem redundância entre servidores. Os dados persistem em volumes Docker. O espelho de autenticação em `.local/banco` serve para consulta e não substitui backup. A avaliação com a base real e o ensaio do grupo permanecem necessários antes da apresentação final.


## Entrada pelo celular e dashboard

O operador configura o Google Drive pela interface: envia o JSON OAuth Web do grupo, conecta uma conta, escolhe uma pasta e define o local de cada lote. No celular, basta enviar o original para essa pasta. O importador consulta a cada trinta segundos, preserva os bytes e exige EXIF. O Drive é somente uma entrada; SeaweedFS continua sendo o armazenamento definitivo. As configurações, reservas e tentativas persistem no MongoDB, com credenciais Google cifradas. O importador tem identidade OAuth própria e não recebe permissões para escrever medições.

Identificadores do Drive e idempotência evitam reimportar o mesmo arquivo. Uma cópia com bytes, local e captura iguais reutiliza a imagem existente. Falhas possuem retomada, prazo de reserva e limite de três tentativas. A interface mostra o andamento e permite tentar novamente.

O cadastro de locais passou a ser dinâmico: nomes de estufas da simulação não representam os sensores reais. Os filtros, os envios e os gráficos usam os locais cadastrados. O mapeamento real do InfluxDB deve usar esses identificadores.

A dashboard consulta o período e exibe estatísticas e séries separadas por local/sensor, última captura e fotografias com associação e análise. Lacunas superiores a duas cadências não são ligadas no gráfico. Amostras extensas são reduzidas preservando extremos, sem reduzir a base das estatísticas. Não foram implementados alertas.

O fluxo foi verificado com respostas Google emuladas e APIs, JWT, MongoDB e SeaweedFS reais, além dos testes locais. A conexão a uma conta Google real e o ensaio com um celular continuam pendentes do cliente OAuth e da autorização do grupo. Veja [GOOGLE_DRIVE.md](GOOGLE_DRIVE.md).
