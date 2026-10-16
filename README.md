# planilhasAutomatizadas

Automação local para receber comprovantes pelo Telegram ou por uma pasta, validar os dados, registrar lançamentos e pendências no SQLite e exportar uma planilha Excel.

Versão atual do projeto: `0.2.0`.

O comprovante recebido começa como **“comprovante recebido — aguardando conferência”**. O programa não confirma pagamentos automaticamente.

## Instalação no Windows

Requer Python 3.12 ou superior. No PowerShell:

```powershell
git clone URL_DO_REPOSITORIO
cd planilhasAutomatizadas
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

Se o PowerShell bloquear a ativação:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

Dependências testadas: Python 3.12.14, `openpyxl 3.1.5`, `pypdf 6.10.0`, `reportlab 4.4.9` e `Pillow 12.3.0`. A integração com Telegram usa apenas a biblioteca padrão do Python.

## Demonstração local

```powershell
python -m planilhas_automatizadas demo
```

Os documentos fictícios versionados em `examples\entrada` são copiados sem sobrescrever nada para `data\entrada`. O resultado esperado em um banco novo é:

- 3 clientes fictícios;
- 4 lançamentos válidos;
- 5 pendências;
- 1 cópia idêntica reconhecida pelo conteúdo;
- 2 pagamentos legítimos com mesmo cliente, data e valor.

## Configurar o Telegram

1. No Telegram, converse com `@BotFather` e use `/newbot`.
2. Guarde o token recebido. Quem possui esse token controla o bot.
3. Execute:

```powershell
python -m planilhas_automatizadas configurar-telegram
```

4. No `@BotFather`, use `/setprivacy`, escolha o bot e selecione **Disable**.
5. Crie um grupo privado dedicado aos comprovantes.
6. Se o bot já estava no grupo, remova-o e adicione-o novamente.
7. Envie `/vincular` no grupo usando uma conta administradora.

O comando confirma a identidade do administrador e cria `config.local.toml`. Esse arquivo contém o token e está ignorado pelo Git. Também é possível definir temporariamente `TELEGRAM_BOT_TOKEN` no ambiente para substituir o token do arquivo.

Para começar a receber documentos:

```powershell
python -m planilhas_automatizadas telegram
```

O computador e esse comando precisam permanecer ligados. Use `Ctrl+C` para encerrar. Para apenas verificar uma vez:

```powershell
python -m planilhas_automatizadas telegram --uma-vez
```

## Como enviar um comprovante

Envie cada comprovante como documento PDF ao grupo vinculado. A legenda é opcional: o bot primeiro tenta obter os dados do próprio PDF e usa a legenda da mesma mensagem para complementar ou conferir os campos. Se quiser informar os dados manualmente, use:

```text
Cliente: C001
Pedido: PED-1234
Data do pagamento: 11/10/2026
Valor: 150,00
Forma de pagamento: PIX
ID da transação: TX-1234
```

O código do cliente, a data, o valor e a forma de pagamento são obrigatórios para criar um lançamento. Se o PDF e a legenda não fornecerem esses campos com segurança, o documento vira pendência. Textos enviados separadamente do PDF não são associados por suposição.

É possível enviar vários PDFs; o Telegram entrega cada documento como uma atualização e o bot processa um por vez. Uma falha inesperada em um deles fica registrada e não interrompe os seguintes. As respostas incluem o nome original do arquivo e, nas pendências, um resumo do motivo.

O bot aceita novos PDFs de até 20 MB. Ele não recupera o histórico completo do grupo. Fotos, PDFs somente imagem e documentos ilegíveis viram pendência porque OCR ainda não está implementado.

## Comandos

```powershell
python -m planilhas_automatizadas init
python -m planilhas_automatizadas gerar-exemplos
python -m planilhas_automatizadas processar
python -m planilhas_automatizadas exportar
python -m planilhas_automatizadas pendencias
python -m planilhas_automatizadas clientes
python -m planilhas_automatizadas status
python -m planilhas_automatizadas salvar-cliente C004 "Nome do cliente"
python -m planilhas_automatizadas importar-clientes caminho\clientes.csv
python -m planilhas_automatizadas configurar-telegram
python -m planilhas_automatizadas telegram
python -m planilhas_automatizadas demo
```

Para corrigir uma pendência:

```powershell
python -m planilhas_automatizadas pendencias
python -m planilhas_automatizadas corrigir-pendencia 1 --cliente C003
python -m planilhas_automatizadas corrigir-pendencia 2 --valor "120,00"
python -m planilhas_automatizadas descartar-pendencia 3 --motivo "documento fora do fluxo"
```

Campos aceitos: `--cliente`, `--pedido`, `--data`, `--valor`, `--forma` e `--transacao`. O descarte encerra a pendência sem criar lançamento e preserva o arquivo original. Correções, descartes e alterações de clientes atualizam o Excel automaticamente.

O CSV de clientes deve conter as colunas `codigo,nome`. A importação cadastra e atualiza clientes, mas nunca exclui os que já existem. Use `examples\clientes_exemplo.csv` como modelo.

Se a planilha estiver aberta, a alteração continuará salva no SQLite e o comando pedirá que o arquivo seja fechado para uma nova exportação.

O comando `status` mostra contagens, caminhos e o grupo configurado sem revelar o token do bot.

## Formatos reconhecidos

- Mensagem ou legenda UTF-8 com linhas `Rótulo: valor`.
- PDF Layout A: `Cliente`, `Pedido`, `Data do pagamento`, `Valor`, `Forma de pagamento` e `ID da transação`.
- PDF Layout B: `Código do cliente`, `Código da venda`, `Pago em`, `Total`, `Meio` e `ID da operação`.

Na entrada manual, mensagem e PDF devem compartilhar o identificador anterior a `__`, por exemplo `01__mensagem.txt` e `01__comprovante.pdf`.

## Pastas e segurança do Git

```text
examples/entrada/   exemplos fictícios que podem ser versionados
data/entrada/       documentos reais recebidos, ignorados pelo Git
data/originais/     cópias preservadas, ignoradas pelo Git
data/banco/         SQLite, ignorado pelo Git
data/saida/         Excel exportado, ignorado pelo Git
```

Não force a inclusão de `config.local.toml`, `.env`, `data/entrada`, `data/originais`, bancos ou planilhas reais. Comprovantes podem conter dados pessoais e financeiros. Restrinja o acesso ao computador, ao grupo e aos backups.

Para backup, pare o programa e copie juntos `data\banco\automacao.sqlite3` e toda a pasta `data\originais`. O Excel pode ser recriado do banco; alterações manuais no Excel não voltam ao SQLite.

## Publicar no GitHub

O GitHub usa um **repositório**, não uma pasta especial. Crie um repositório vazio, sem adicionar README, `.gitignore` ou licença pelo site, porque estes arquivos já existem localmente. Depois execute:

```powershell
git add .
git status
git commit -m "Primeira versão da automação"
git remote add origin URL_DO_REPOSITORIO
git push -u origin main
```

Antes do `git commit`, confira que `config.local.toml`, `data\entrada`, `data\originais`, o banco e o Excel não aparecem em `git status`.

## Estrutura do código

```text
planilhas_automatizadas/
  cli.py          comandos do terminal
  clients.py      cadastro e importação de clientes
  db.py           esquema e conexão SQLite
  examples.py     dados fictícios
  extract.py      leitura e normalização
  processing.py   validação, deduplicação e pendências
  excel.py        exportação do banco
  telegram.py     configuração e recebimento pelo Bot API
tests/             testes automatizados
```

## Documentação

- [PRD.md](PRD.md): problema, público, escopo, regras e critérios de sucesso.
- [AGENTS.md](AGENTS.md): invariantes para agentes e colaboradores técnicos.
- [ROADMAP.md](ROADMAP.md): próximas validações e evolução condicionada a evidências.
- [CHANGELOG.md](CHANGELOG.md): histórico de mudanças relevantes.
- [SECURITY.md](SECURITY.md): proteção de tokens, comprovantes e dados pessoais.
- [CONTRIBUTING.md](CONTRIBUTING.md): preparação, testes e envio de contribuições.
- [docs/ARQUITETURA.md](docs/ARQUITETURA.md): fluxo técnico, persistência e recuperação.
- [docs/RUNBOOK.md](docs/RUNBOOK.md): operação, backup e resposta a falhas.
- [docs/INSTALADOR_WINDOWS.md](docs/INSTALADOR_WINDOWS.md): plano para instalador, atualizações e futura interface.
- [FLUXO.md](FLUXO.md): pseudocódigo dos fluxos local e Telegram.

## Limitações atuais

- O processo precisa ficar aberto para receber mensagens.
- Apenas um bot e um grupo ficam vinculados por instalação.
- Não há OCR, interface gráfica, serviço do Windows ou hospedagem 24 horas.
- O bot recebe apenas mensagens novas disponibilizadas pela Bot API.
- Os layouts reais ainda precisam ser validados com documentos anonimizados.
- Os lançamentos precisam de conferência humana.
