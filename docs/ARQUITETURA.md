# Arquitetura

## Visão geral

O projeto é uma aplicação Python local com duas portas de entrada e um único fluxo de domínio:

```text
Telegram ─┐
          ├─> arquivo preservado ─> processamento ─> SQLite ─> Excel
Pasta ────┘                         │
                                    └─> histórico e pendências
```

O bot não contém uma segunda implementação das regras. Ele baixa o documento e chama o mesmo processamento usado pela linha de comando.

## Responsabilidade dos módulos

- `cli.py`: comandos locais e inicialização do bot.
- `telegram.py`: comunicação com a API, autorização do grupo e tradução de mensagens em comandos.
- `processing.py`: orquestra extração, validação, deduplicação, lançamento e pendências.
- `clients.py`: cadastra clientes individualmente ou por CSV sem exclusão implícita.
- `extract.py`: lê o texto do PDF e identifica campos candidatos.
- `db.py`: esquema, consultas e transações SQLite.
- `excel.py`: cria a projeção `.xlsx` de forma atômica.
- `paths.py`: caminhos de dados e configuração.
- `examples.py`: dados totalmente fictícios para demonstração.

## Fonte de verdade

O SQLite guarda clientes, documentos, lançamentos, pendências, histórico e atualizações do Telegram. A planilha pode ser apagada e recriada sem perda de estado. Alterar a planilha não altera o banco.

## Fluxo de processamento

1. O arquivo recebido é validado, salvo com nome seguro e mantém o nome original no banco.
2. O conteúdo recebe um hash SHA-256.
3. Documento repetido é reconhecido antes de um novo lançamento.
4. O extrator produz candidatos a campos.
5. O processador resolve o cliente e valida os campos obrigatórios.
6. Ambiguidade ou conflito cria uma pendência.
7. Um caso válido cria o lançamento em centavos e registra o histórico.
8. A exportação lê o estado confirmado do banco e substitui o Excel somente após gravar o arquivo temporário com sucesso.
9. Correções, descartes e alterações de clientes regeneram a projeção Excel depois que a transação SQLite é concluída.

## Idempotência

- O hash evita dois documentos iguais.
- O identificador de transação ajuda a detectar comprovantes diferentes da mesma operação.
- O identificador da atualização evita repetir mensagens do Telegram.
- O identificador único do arquivo ajuda a reconhecer reenvios.

Essas barreiras são complementares; nenhuma delas deve ser removida apenas porque outra já existe.

## Limites de confiança

- Token e grupo autorizado vêm da configuração local.
- Legendas, nomes de arquivo, PDF e mensagens são entradas não confiáveis.
- O conteúdo do comprovante é usado para registro, não como confirmação bancária.
- A API do Telegram é externa e pode falhar; o estado durável fica local.

## Recuperação de falhas

- Falha antes da gravação: o documento pode ser reenviado ou reprocessado.
- Falha após a gravação: as chaves de idempotência impedem um lançamento duplicado.
- Falha no Excel: o banco permanece íntegro e a exportação pode ser repetida.
- Campo incerto: a pendência preserva o caso para decisão humana.
- Falha inesperada em um documento do Telegram: o erro é registrado e os demais itens do lote continuam; falhas de rede permanecem sujeitas a nova tentativa.

## Decisões arquiteturais atuais

- Long polling evita servidor público e configuração de webhook no MVP.
- SQLite atende ao uso local de uma única instalação.
- Configuração TOML mantém a instalação compreensível sem serviço externo.
- A biblioteca padrão atende à API do Telegram; não há SDK específico.
- OCR será avaliado apenas depois de medir a necessidade com amostras reais.
