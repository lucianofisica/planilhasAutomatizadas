# Fluxo da primeira versão

## Entrada local

Os arquivos relacionados usam o mesmo identificador antes de `__`:

```text
01__mensagem.txt
01__comprovante.pdf
```

O programa não associa documentos pela data, pela ordem de chegada ou pela proximidade entre arquivos.

## Entrada pelo Telegram

O usuário envia o comprovante como documento PDF. A legenda da mesma mensagem é opcional e pode complementar os campos. O bot cria o identificador usando o grupo e a mensagem do Telegram, salva o PDF e a eventual legenda em `data/entrada` e chama o mesmo processamento local.

O grupo é vinculado por um administrador com `/vincular`. Mensagens de outros grupos, mensagens sem PDF e atualizações repetidas são ignoradas e registradas. O token nunca deve entrar no Git.

## Pseudocódigo

```text
para cada grupo da pasta de entrada:
    calcular o SHA-256 de cada arquivo
    copiar o original para a pasta de preservação, sem sobrescrever
    se todos os hashes já estiverem no banco:
        registrar que são conhecidos e encerrar o grupo

    extrair campos do texto e do PDF
    comparar as informações das duas fontes
    validar cliente, data, valor e forma de pagamento

    se houver dado ausente, inválido, conflitante ou duplicação possível:
        gravar ou atualizar uma pendência única
    senão:
        gravar um lançamento aguardando conferência

ao exportar:
    ler clientes, lançamentos e pendências do SQLite
    criar as três abas do Excel
    substituir a exportação anterior somente depois de salvar a nova com sucesso

quando o Telegram estiver ativo:
    buscar novas mensagens por long polling
    aceitar somente o grupo previamente vinculado
    aceitar somente documentos PDF de até 20 MB
    baixar o PDF e salvar a legenda como mensagem associada
    executar o fluxo local acima
    registrar o update_id para não repetir o processamento
    responder no grupo com lançamento, pendência ou duplicação
    se um documento falhar inesperadamente, registrar o erro e continuar o lote
```

O Excel é uma saída do banco. Alterações manuais na planilha não voltam para o SQLite.
