# Changelog

As mudanças relevantes deste projeto serão registradas aqui. O formato segue a ideia do [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) e as versões usam versionamento semântico quando houver publicação.

## [Não publicado]

## [0.2.0] — 2026-10-15

### Alterado

- O bot preserva o nome original do PDF e o inclui nas respostas.
- Respostas de pendência mostram um motivo resumido.
- A mensagem de vinculação informa corretamente que a legenda é opcional.
- Correções, descartes e alterações de clientes regeneram o Excel automaticamente após salvar o SQLite.
- Uma falha inesperada em um documento não interrompe os demais itens do lote.

### Adicionado

- Comando `descartar-pendencia` encerra casos fora do fluxo sem criar lançamento ou apagar o original.
- Comandos para listar, salvar e importar clientes por CSV, sem exclusão implícita.
- Comando `status` resume banco, planilha e Telegram sem exibir o token.

### Verificação

- Vinte e um testes automatizados aprovados.
- Recebimento e respostas validados manualmente em grupo privado do Telegram.

## [0.1.0] — 2026-10-11

### Adicionado

- Processamento local de comprovantes em PDF.
- Extração de cliente, data, valor, forma de pagamento e identificador de transação.
- Persistência em SQLite com histórico, pendências e deduplicação.
- Exportação atômica para planilha Excel.
- Bot do Telegram por long polling, restrito a um grupo vinculado.
- Comandos para inicialização, pendências, correção, processamento e exportação.
- Arquivos de demonstração com dados fictícios.
- Testes automatizados do fluxo local e da integração isolada do Telegram.
- Documentação de produto, arquitetura, segurança, contribuição e operação.

### Segurança

- Configuração local, tokens, banco, comprovantes e saídas são ignorados pelo Git.
- Fórmulas provenientes de dados são neutralizadas na exportação Excel.
- Downloads do Telegram têm limite de tamanho e nomes de arquivo são saneados.
- Atualizações e arquivos do Telegram são deduplicados.

### Verificação

- Doze testes automatizados aprovados.
- Integração real com o Telegram ainda requer validação com token e grupo do operador.
