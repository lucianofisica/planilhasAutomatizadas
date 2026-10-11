# PRD — Planilhas Automatizadas

## Estado do produto

- Versão inicial: `0.1.0`
- Estado: MVP funcional, aguardando validação com comprovantes e planilhas reais
- Interface principal: bot do Telegram em grupo privado
- Alternativa operacional: processamento local por linha de comando

## Problema

O lançamento manual de comprovantes de pagamento em planilhas consome tempo, favorece duplicidades e dificulta rastrear o que foi processado, rejeitado ou deixado para revisão.

## Público-alvo

Pequenas equipes administrativas que recebem comprovantes em um grupo privado e mantêm o controle financeiro em planilhas Excel.

## Proposta de valor

Receber um comprovante, identificar os dados principais, registrar o evento de forma auditável e gerar uma planilha atualizada sem alterar o arquivo original.

## Objetivos do MVP

1. Receber comprovantes em PDF pelo Telegram ou por uma pasta local.
2. Associar cada comprovante a um cliente cadastrado.
3. Extrair data, valor, forma de pagamento e identificador da transação quando disponíveis.
4. Impedir o processamento repetido do mesmo documento.
5. Enviar casos ambíguos para pendência, sem adivinhar dados.
6. Manter o SQLite como fonte de verdade e produzir Excel como saída.
7. Permitir auditoria por meio do histórico de processamento.

## Jornadas principais

### Telegram

1. O administrador inicia o bot e vincula um grupo privado.
2. Um usuário envia o PDF com o código ou nome exato do cliente na legenda.
3. O bot baixa o arquivo, preserva o original e executa o processamento.
4. O bot informa se houve lançamento, duplicidade, pendência ou erro.
5. A planilha é atualizada automaticamente; pendências e correções são administradas pela linha de comando.

### Processamento local

1. O operador coloca os PDFs em `data/entrada/`.
2. Executa o comando de processamento.
3. Consulta pendências e exporta a planilha.

## Regras de negócio

- Valores monetários são armazenados em centavos; `float` não é aceito como representação persistida.
- O arquivo original é preservado e seu SHA-256 identifica documentos repetidos.
- Um comprovante só é lançado quando o cliente e os campos obrigatórios puderem ser determinados com segurança.
- Cliente ausente ou ambíguo gera pendência.
- Identificador de transação repetido gera pendência para revisão.
- Um comprovante representa evidência recebida, não confirmação bancária do pagamento.
- A planilha Excel é uma projeção do banco; não é a fonte de verdade.
- Apenas mensagens do grupo autorizado podem iniciar processamento pelo bot.

## Escopo atual

- PDFs com texto selecionável.
- Estrutura de clientes no banco e carga de dados fictícios para demonstração.
- Persistência local em SQLite.
- Exportação para `.xlsx`.
- Bot do Telegram por long polling.
- Um bot e um grupo autorizado por instalação.
- Operação em Windows, macOS ou Linux com Python compatível.

## Fora do escopo atual

- OCR de imagens ou PDFs digitalizados.
- Validação direta em banco ou adquirente.
- Integração com WhatsApp.
- Painel web multiusuário.
- Hospedagem em nuvem e alta disponibilidade.
- Vários grupos ou empresas na mesma instalação.
- Edição manual da planilha com sincronização de volta para o banco.

## Critérios de sucesso do MVP

- Um novo usuário consegue instalar e executar a demonstração seguindo apenas o README.
- O mesmo arquivo não cria dois documentos nem dois lançamentos.
- Casos incertos ficam visíveis como pendência.
- Uma falha na exportação não remove lançamentos do banco.
- Nenhum token, comprovante real ou banco local aparece no Git.
- A suíte automatizada permanece verde.

## Decisões que exigem validação real

- Formatos de comprovante mais frequentes.
- Forma mais simples de cadastrar e atualizar clientes reais, provavelmente CSV ou CLI.
- Colunas e aparência da planilha usada pela equipe.
- Campos mínimos realmente necessários para lançamento.
- Volume diário e necessidade de OCR ou execução como serviço.
