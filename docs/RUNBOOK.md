# Runbook operacional

Procedimentos para operar e recuperar a instalação. Antes de qualquer correção que envolva dados, pare o bot e preserve uma cópia do banco e dos comprovantes originais.

## Verificação rápida

```powershell
python -m unittest discover -s tests -v
python -m planilhas_automatizadas init
python -m planilhas_automatizadas status
python -m planilhas_automatizadas pendencias
python -m planilhas_automatizadas telegram --uma-vez
```

O último comando consulta o Telegram uma vez e encerra, sendo útil para diagnosticar configuração sem deixar o processo aberto.

## O bot não responde

1. Confirme que o processo está em execução e que há acesso à internet.
2. Confirme que `config.local.toml` existe e contém um token válido.
3. Execute o bot uma vez e leia a mensagem de erro, sem compartilhar o token.
4. Confirme que o grupo foi vinculado pelo administrador.
5. Se o bot não recebe mensagens do grupo, revise a privacidade no BotFather e remova e adicione o bot novamente após a alteração.
6. Se usar legenda, confirme que ela foi enviada na mesma mensagem do PDF.
7. Consulte `pendencias` na linha de comando e envie um PDF de teste fictício no grupo autorizado.

## O comprovante virou pendência

1. Execute `python -m planilhas_automatizadas pendencias`.
2. Verifique se a legenda contém o código ou nome exato de um único cliente.
3. Confirme se o PDF tem texto selecionável e contém data, valor e forma de pagamento.
4. Não force um lançamento se houver dúvida sobre cliente ou transação.
5. Corrija com `corrigir-pendencia ID` somente depois de entender a causa.
6. Se o documento não pertencer ao fluxo, use `descartar-pendencia ID --motivo "..."`; o original será preservado.

## Um arquivo falhou durante um lote

O bot registra a atualização com erro, avisa no grupo autorizado e continua com os documentos seguintes. Consulte o terminal e `status`, corrija a causa e reenvie apenas o arquivo afetado. Erros de rede do Telegram interrompem a consulta para permitir nova tentativa sem avançar indevidamente.

## A planilha não foi gerada

1. Feche a planilha caso esteja aberta no Excel.
2. Confira espaço em disco e permissão na pasta `data/saida/`.
3. Execute `python -m planilhas_automatizadas exportar`.
4. Consulte o estado do banco; uma falha de exportação não deve apagar lançamentos.

## Backup

Com o bot parado, copie em conjunto:

- o arquivo SQLite em `data/banco/`;
- `data/originais/`;
- `config.local.toml`, guardado separadamente e com acesso restrito.

Não é necessário guardar `data/saida/`, pois a planilha é regenerável. Mantenha ao menos uma cópia fora do computador de operação e proteja o backup com criptografia.

## Restauração

1. Pare o bot.
2. Renomeie o estado atual em vez de apagá-lo.
3. Restaure o banco e a pasta de originais do mesmo backup.
4. Restaure a configuração local sem colocá-la no Git.
5. Execute `pendencias` e exporte uma nova planilha.
6. Compare totais e quantidade de lançamentos antes de retomar o uso.

Nunca combine um banco de uma data com originais de outra sem análise, pois isso quebra a trilha de auditoria.

## Suspeita de banco corrompido

1. Pare imediatamente todas as instâncias do programa.
2. Faça uma cópia binária do arquivo afetado.
3. Não inicialize uma base nova sobre o mesmo caminho.
4. Tente uma restauração em outra pasta e valide os totais.
5. Se não houver backup válido, procure suporte técnico antes de executar ferramentas de reparo.

## Token ou dados expostos

Siga `SECURITY.md`. Rotacione o token primeiro; limpar o histórico sem revogar a credencial não encerra o risco.
