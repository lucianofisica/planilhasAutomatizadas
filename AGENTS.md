# Instruções para agentes e colaboradores

Este arquivo é o contrato permanente para mudanças neste repositório. Preserve estas regras mesmo quando uma tarefa não as repetir.

## Princípios

- Prefira a solução mais simples que satisfaça o requisito atual.
- Use a biblioteca padrão antes de adicionar dependências.
- Mantenha módulos pequenos e regras de negócio explícitas.
- Não crie abstrações, configurações ou integrações para necessidades hipotéticas.
- Documentação voltada ao usuário deve permanecer em português claro.

## Invariantes do domínio

- O SQLite é a fonte de verdade; o Excel é uma saída regenerável.
- Dinheiro é armazenado em centavos, nunca em `float`.
- Arquivos originais são preservados.
- SHA-256 identifica documentos repetidos.
- Dados ambíguos geram pendência; não invente cliente, data, valor ou transação.
- Receber um comprovante não equivale a confirmar o pagamento no banco.
- Processamento repetido deve ser idempotente.

## Segurança e privacidade

- Nunca versione `config.local.toml`, tokens, bancos, comprovantes, planilhas geradas ou dados pessoais reais.
- Não registre o token do Telegram em mensagens ou logs.
- Use somente dados fictícios e claramente identificados em testes e exemplos.
- Não processe mensagens de chats diferentes do grupo autorizado.
- Não remova, sobrescreva nem migre dados reais sem cópia recuperável e autorização explícita.
- Trate nomes de arquivo, legendas e conteúdo recebido como dados não confiáveis.

## Alterações no banco e no processamento

- Mudanças de esquema devem funcionar sobre um banco existente e preservar seus dados.
- Grave no banco antes de exportar a planilha.
- Se uma operação puder ser repetida após falha, mantenha uma chave de idempotência.
- Registre no histórico eventos importantes, sem incluir segredos.

## Alterações no Telegram

- Mantenha o bot restrito ao grupo vinculado.
- Preserve a deduplicação por atualização e por arquivo.
- Mantenha limites explícitos de tamanho e tempo de rede.
- Testes não devem depender da API real do Telegram.

## Fluxo de trabalho

Antes de concluir uma mudança:

1. Revise os pontos de chamada afetados.
2. Execute `python -m unittest discover -s tests -v`.
3. Atualize README, PRD, arquitetura ou runbook se o comportamento mudou.
4. Registre mudanças visíveis ao usuário no `CHANGELOG.md`.
5. Confira `git status --short --untracked-files=all` para evitar dados locais.

Não faça commit, push, publicação ou alteração de histórico sem pedido explícito do responsável pelo repositório.
