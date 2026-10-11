# Como contribuir

Contribuições devem preservar a simplicidade do projeto e a segurança dos dados processados.

## Preparação

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

Em macOS ou Linux, ative o ambiente com `source .venv/bin/activate`.

## Antes de implementar

- Leia `PRD.md` e `AGENTS.md`.
- Confirme se o comportamento já está previsto no `ROADMAP.md`.
- Para mudanças no fluxo, consulte `docs/ARQUITETURA.md`.
- Não use comprovantes ou clientes reais como fixture.

## Regras para mudanças

- Faça uma alteração coesa por branch ou pull request.
- Inclua teste para correções e novas regras de negócio.
- Simule a API do Telegram nos testes; não faça chamadas reais.
- Evite dependências quando a biblioteca padrão resolver com clareza.
- Atualize a documentação afetada e a seção `Não publicado` do changelog.
- Não altere arquivos gerados, bancos ou conteúdo de `data/` para representar código-fonte.

## Verificação final

```powershell
python -m unittest discover -s tests -v
python -m planilhas_automatizadas demo
git status --short --untracked-files=all
```

O comando de demonstração usa somente dados fictícios e grava artefatos ignorados pelo Git.

## Pull request

Descreva:

- qual problema foi resolvido;
- qual comportamento mudou;
- como a mudança foi testada;
- se há impacto em banco, configuração, segurança ou operação;
- quais limitações permanecem.
