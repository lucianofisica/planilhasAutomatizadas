# Segurança

Este projeto processa comprovantes, nomes de clientes e valores financeiros. Mesmo em uma instalação local, esses dados devem ser tratados como confidenciais.

## O que nunca deve entrar no Git

- Token do bot ou qualquer outro segredo.
- `config.local.toml`.
- Banco SQLite local.
- Comprovantes reais e suas cópias.
- Planilhas exportadas com dados reais.
- Logs contendo dados pessoais ou financeiros.

O `.gitignore` cobre os caminhos padrão, mas ele não substitui a revisão de `git status` antes de cada commit.

## Configuração recomendada

- Use um grupo privado exclusivo para a operação.
- Adicione somente pessoas autorizadas.
- Use um bot criado especificamente para esta instalação.
- Restrinja o acesso ao computador e à pasta `data/`.
- Mantenha sistema operacional e Python atualizados.
- Faça backups criptografados quando os arquivos forem copiados para mídia ou nuvem.

## Se um token vazar

1. Pare o bot.
2. Revogue ou gere novamente o token no BotFather.
3. Atualize a configuração local.
4. Verifique commits, issues, logs e mensagens onde o token possa ter aparecido.
5. Remova o segredo do histórico antes de publicar o repositório; apenas apagar o arquivo em um commit posterior não é suficiente.

## Se dados reais entrarem no Git

Interrompa o compartilhamento do repositório, preserve uma cópia para análise e trate o caso como incidente de privacidade. Limpe o histórico com uma ferramenta apropriada antes de republicar e considere os dados comprometidos se o repositório já esteve acessível a terceiros.

## Relato de vulnerabilidade

Não publique tokens, dados pessoais ou detalhes exploráveis em uma issue aberta. Use o recurso privado de relato de vulnerabilidade do GitHub, se habilitado, ou um canal privado indicado pelo responsável do repositório.

## Limites conhecidos

- O banco e os arquivos locais não são criptografados pelo aplicativo.
- A segurança em repouso depende das permissões e da criptografia do computador.
- O bot confirma processamento do documento, não autenticidade nem liquidação bancária.
- Ainda não houve teste de segurança independente.
