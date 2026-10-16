# Roadmap

O roadmap registra direção e critérios de avanço. Datas só serão adicionadas quando houver uma necessidade operacional real.

## 0. Fundação do MVP — concluída

- [x] Processamento local de PDFs com texto.
- [x] Estrutura de clientes e carga fictícia para demonstração.
- [x] Persistência em SQLite e histórico auditável.
- [x] Deduplicação de documentos e transações.
- [x] Fila de pendências.
- [x] Exportação para Excel.
- [x] Bot do Telegram com grupo vinculado.
- [x] Exemplos fictícios e testes automatizados.
- [x] Proteção de segredos e dados locais no Git.

## 1. Preparação operacional — concluída na 0.2.0

- [x] Identificar o arquivo e resumir a causa nas respostas do bot.
- [x] Permitir correção e descarte auditável de pendências.
- [x] Cadastrar e atualizar clientes por CLI ou CSV, sem exclusão implícita.
- [x] Regenerar o Excel automaticamente depois de alterações no SQLite.
- [x] Exibir diagnóstico da instalação sem revelar o token.
- [x] Manter o restante do lote quando um documento falhar.
- [x] Validar o bot em um grupo privado com arquivos de teste.

## 2. Adaptação ao fluxo real — aguardando insumos

- [ ] Levantar com a operadora os campos obrigatórios, convenções e decisões de revisão.
- [ ] Mapear as colunas e o formato da planilha real usando uma cópia anonimizada.
- [ ] Validar e adaptar extratores com amostras reais anonimizadas.
- [ ] Executar um piloto assistido e medir volume, erros e pendências.
- [ ] Avaliar OCR apenas com base na proporção de documentos sem texto selecionável.
- [ ] Definir a licença do repositório antes de torná-lo público.

**Insumos para começar:** planilha-modelo anonimizada, amostras representativas sem dados pessoais e respostas sobre os campos obrigatórios e o fluxo de conferência.

**Critério de saída:** uma semana de uso assistido, sem perda nem duplicação de lançamento, com os casos incertos direcionados a pendências.

## 3. Tela e distribuição para Windows — depois da validação real

- [ ] Separar os dados persistentes da pasta de instalação.
- [ ] Criar a tela principal e a experiência de primeiro uso.
- [ ] Empacotar a tela, o processamento e suas dependências.
- [ ] Criar instalador por usuário e atalho no menu Iniciar.
- [ ] Automatizar releases e checksums no GitHub.
- [ ] Oferecer verificação de atualização pela tela.
- [ ] Validar instalação e atualização em um Windows limpo.

O instalador não será criado antes da tela. O plano completo e os critérios de aceite estão em `docs/INSTALADOR_WINDOWS.md`.

**Critério de entrada:** fluxo real da planilha estabilizado e ações da interface confirmadas com a operadora.

## 4. Robustez operacional — depois da validação

- [ ] Definir inicialização automática no ambiente onde o bot ficará ligado.
- [ ] Adicionar política simples de backup e retenção baseada no volume observado.
- [ ] Melhorar mensagens e diagnósticos a partir de falhas reais.
- [ ] Avaliar uma estratégia explícita de migração de esquema quando a primeira mudança incompatível surgir.

**Critério de entrada:** fluxo real estabilizado e computador de execução definido.

## 5. Extração avançada — condicional

- [ ] Avaliar OCR apenas se PDFs digitalizados representarem volume relevante.
- [ ] Adicionar novos layouts de comprovante conforme amostras reais.
- [ ] Avaliar regras por instituição apenas quando a extração genérica não bastar.

**Critério de entrada:** métricas demonstrando que a extração atual é insuficiente.

## 6. Outras integrações — não planejada para o MVP

- [ ] Reavaliar WhatsApp somente com justificativa de negócio e orçamento para API oficial.
- [ ] Considerar painel web ou múltiplos grupos somente se houver mais de uma equipe operando a instalação.

## Itens deliberadamente adiados

- OCR.
- Nuvem e alta disponibilidade.
- Sincronização bidirecional com Excel.
- Aplicativo móvel ou interface web.
- Arquitetura de plugins para extratores.
