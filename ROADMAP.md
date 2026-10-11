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

## 1. Validação operacional — próxima

- [ ] Validar a extração com amostras reais devidamente anonimizadas.
- [ ] Adaptar colunas e formato da exportação à planilha usada pela equipe.
- [ ] Criar um fluxo simples para cadastrar e atualizar clientes reais.
- [ ] Documentar as convenções reais para cliente e legenda.
- [ ] Medir volume, tipos de erro e quantidade de pendências.
- [ ] Fazer um teste assistido do bot em grupo privado.
- [ ] Definir a licença do repositório antes de torná-lo público.

**Critério de saída:** uma semana de uso assistido, sem perda nem duplicação de lançamento, com os casos incertos direcionados a pendências.

## 2. Robustez operacional — depois da validação

- [ ] Definir inicialização automática no ambiente onde o bot ficará ligado.
- [ ] Adicionar política simples de backup e retenção baseada no volume observado.
- [ ] Melhorar mensagens e diagnósticos a partir de falhas reais.
- [ ] Avaliar uma estratégia explícita de migração de esquema quando a primeira mudança incompatível surgir.

**Critério de entrada:** fluxo real estabilizado e computador de execução definido.

## 3. Extração avançada — condicional

- [ ] Avaliar OCR apenas se PDFs digitalizados representarem volume relevante.
- [ ] Adicionar novos layouts de comprovante conforme amostras reais.
- [ ] Avaliar regras por instituição apenas quando a extração genérica não bastar.

**Critério de entrada:** métricas demonstrando que a extração atual é insuficiente.

## 4. Outras integrações — não planejada para o MVP

- [ ] Reavaliar WhatsApp somente com justificativa de negócio e orçamento para API oficial.
- [ ] Considerar painel web ou múltiplos grupos somente se houver mais de uma equipe operando a instalação.

## Itens deliberadamente adiados

- OCR.
- Nuvem e alta disponibilidade.
- Sincronização bidirecional com Excel.
- Aplicativo móvel ou interface web.
- Arquitetura de plugins para extratores.
