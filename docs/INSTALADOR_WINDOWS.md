# Plano da tela e do instalador para Windows

## Decisão atual

O instalador será implementado junto com a primeira interface gráfica, depois que o fluxo real da planilha estiver validado. Não haverá um instalador provisório baseado apenas em janelas de terminal. Isso evita empacotar uma experiência que seria substituída logo depois e permite testar instalação, tela e atualização como um único produto.

Antes dessa entrega, o programa precisa separar os dados do aplicativo e ter um processo seguro de atualização. Um executável sem essas garantias poderia perder configuração em uma atualização ou tentar gravar banco e comprovantes em uma pasta protegida do Windows.

A primeira distribuição será um instalador por usuário, sem exigir permissão de administrador. O aplicativo ficará em `%LOCALAPPDATA%\Programs\PlanilhasAutomatizadas` e os dados persistentes em `%LOCALAPPDATA%\PlanilhasAutomatizadas`. Atualizar ou desinstalar o programa não apagará banco, configuração nem comprovantes.

## Experiência pretendida

1. O cliente baixa `PlanilhasAutomatizadas-Setup-X.Y.Z.exe` de uma release oficial do GitHub.
2. Dá dois cliques, aceita os termos e conclui a instalação.
3. Usa uma única tela para configurar o Telegram, iniciar a automação, consultar o estado e verificar atualizações.
4. Uma versão nova é instalada por cima da anterior e reaproveita os dados existentes.

Até a interface ficar pronta, a linha de comando continuará sendo usada apenas no desenvolvimento e nos testes assistidos. O bot continuará precisando ficar em execução para receber mensagens.

## Tasks, na ordem

### WIN-001 — tornar os dados independentes da instalação

- Usar `%LOCALAPPDATA%\PlanilhasAutomatizadas` quando o programa estiver empacotado.
- Manter os caminhos atuais durante desenvolvimento e testes.
- Permitir um diretório temporário explícito nos testes.
- Preservar SQLite, token, originais e Excel em atualizações.
- Definir uma migração recuperável para instalações feitas manualmente.

**Aceite:** executar o aplicativo em uma pasta somente leitura continua criando e lendo os dados no perfil do usuário.

### WIN-002 — criar a tela e a experiência de primeiro uso

- Criar uma interface simples em português com `tkinter`.
- Oferecer as ações: configurar Telegram, iniciar ou parar o bot, mostrar estado, administrar clientes e pendências, abrir a planilha e sair.
- Mostrar erros acionáveis sem exibir o token.
- Reutilizar os comandos existentes; não duplicar regras de negócio.

**Aceite:** uma pessoa que já possui o token consegue configurar e iniciar o bot sem digitar comandos.

### WIN-003 — empacotar o aplicativo

- Usar PyInstaller em modo `onedir`, mais simples de diagnosticar e atualizar que `onefile`.
- Incluir dependências, exemplos fictícios e licenças necessárias.
- Manter banco, comprovantes, configuração e Excel fora do pacote.
- Gerar o executável somente pelo processo de build; não versionar binários no Git.

**Aceite:** o pacote funciona em uma instalação limpa e suportada do Windows sem Python instalado.

### WIN-004 — criar o instalador

- Usar Inno Setup com identificador permanente do aplicativo.
- Instalar por usuário, sem privilégios administrativos.
- Criar atalhos para abrir a tela principal e desinstalar.
- Não remover dados do usuário na desinstalação automática.
- Exibir claramente a versão instalada.

**Aceite:** instalar uma versão nova sobre a anterior preserva configuração, banco e originais.

### WIN-005 — automatizar releases no GitHub

- Executar os testes antes do build.
- Gerar o instalador em um runner Windows quando uma tag `vX.Y.Z` for publicada.
- Validar que a tag e a versão do código são iguais.
- Publicar o instalador e seu SHA-256 na release.
- Nunca incluir token, banco ou comprovantes no artefato.

**Aceite:** uma release oficial produz um instalador reproduzível sem etapas manuais no computador do desenvolvedor.

### WIN-006 — atualização simples e segura

- Adicionar a ação **Verificar atualizações** à tela principal.
- Consultar apenas as releases oficiais do repositório, com limite de tempo de rede.
- Informar a versão disponível e abrir a página oficial para baixar o novo instalador.
- O novo instalador atualiza os binários e preserva os dados.
- Não baixar e executar silenciosamente um arquivo enquanto os instaladores não forem assinados.

**Aceite:** o cliente verifica a versão com um clique e instala a atualização por cima da anterior sem reconfigurar o bot.

### WIN-007 — validar antes da entrega

- Testar instalação, atualização e desinstalação em uma máquina virtual Windows limpa.
- Testar nomes de usuário e caminhos com espaços e acentos.
- Confirmar que o Excel aberto não causa perda no SQLite.
- Confirmar que o Windows Defender não detecta comportamento indevido.
- Documentar instalação, atualização, backup e recuperação.

**Aceite:** checklist de instalação e atualização aprovado, sem perda de dados.

## Assinatura e atualizações automáticas

Um instalador não assinado pode exibir um alerta do SmartScreen. Para clientes externos, a publicação estável deve usar um certificado de assinatura de código. Atualização totalmente silenciosa só será considerada depois da assinatura e da validação do mecanismo de release. Até lá, o fluxo seguro é verificar com um clique e executar o instalador oficial.

## Tela incluída no primeiro instalador

A interface será detalhada depois que o fluxo real da planilha estiver estabilizado e será entregue junto com o primeiro instalador. A primeira opção será `tkinter`, incluído no Python, para evitar uma nova plataforma e dependências de frontend.

Tela inicial planejada:

- estado do bot e botões para iniciar ou parar;
- configuração do Telegram;
- clientes e importação de CSV;
- pendências, correção e descarte;
- acesso à planilha e à pasta de dados;
- backup e restauração orientados;
- versão instalada e verificação de atualização;
- últimos eventos sem segredos ou dados financeiros desnecessários.

A interface chamará as funções de domínio existentes. Ela não terá uma segunda implementação do processamento.

## Decisões pendentes antes da publicação

- Versões do Windows que serão oficialmente suportadas.
- Instalação somente para o usuário atual ou para todos os usuários.
- Repositório público ou canal privado para releases.
- Aquisição de certificado de assinatura de código.
- Responsável por publicar e validar cada release.
- Política de backup e retenção dos dados locais.

