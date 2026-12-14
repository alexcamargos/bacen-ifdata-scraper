# Guia de Release e Publicação no PyPI

Este documento descreve o fluxo mantido pelo projeto para versionar releases e publicar distribuições do pacote `bacen-ifdata-scraper` no PyPI.

## Versionamento

O projeto adota [Versionamento Semântico](https://semver.org/lang/pt-BR/) (`MAJOR.MINOR.PATCH`). A versão é mantida em dois locais sincronizados:

- `[project].version` em [pyproject.toml](../pyproject.toml)
- `MAJOR`, `MINOR` e `MICRO` em [version.py](../src/bacen_ifdata/utilities/version.py)

Para atualizar a versão e sincronizar `uv.lock`, use o `bump-my-version` configurado em `pyproject.toml`:

```bash
uv run bump-my-version bump patch   # ou minor / major
```

Se preferir atualizar apenas via `uv`, lembre-se de manter `src/bacen_ifdata/utilities/version.py` e `CITATION.cff` alinhados à nova versão.

## Checklist Pré-Release

Antes de enviar a nova versão à branch `main`:

1. Atualize [CHANGELOG.md](../CHANGELOG.md), movendo os itens de `[Unreleased]` para a nova seção `[X.Y.Z] - AAAA-MM-DD` com o link de comparação correspondente.
2. Atualize o campo `version` e `date-released` em [CITATION.cff](../CITATION.cff).
3. Atualize referências de versão em [docs/USAGE.md](USAGE.md), se necessário.
4. Execute as verificações de qualidade e testes:

   ```bash
   uv run ruff check .
   uv run mypy src/
   uv run pytest
   ```

5. Valide o empacotamento local sem fontes locais extras:

   ```bash
   uv build --no-sources
   ```

## Publicação Automatizada no PyPI (Trusted Publisher)

A cada push na branch `main`, o workflow [publish-pypi.yml](../.github/workflows/publish-pypi.yml) executa o fluxo abaixo:

1. Consulta na API JSON do PyPI se a versão declarada em `[project].version` já está publicada.
2. Caso a versão retorne `HTTP 200`, encerra o workflow sem republicar.
3. Caso retorne `HTTP 404`, gera a wheel (`.whl`) e a distribuição fonte (`.tar.gz`) com `uv build --no-sources`.
4. Envia os artefatos ao PyPI usando autenticação OIDC (`pypa/gh-action-pypi-publish`), sem necessidade de token estático no GitHub.

### Configuração Inicial do Trusted Publisher

No primeiro uso (ou ao recriar a integração), cadastre um Trusted Publisher em [PyPI Publishing Settings](https://pypi.org/manage/project/bacen-ifdata-scraper/settings/publishing/) com os parâmetros abaixo:

| Campo | Valor |
| :--- | :--- |
| Owner | `alexcamargos` |
| Repository name | `bacen-ifdata-scraper` |
| Workflow name | `publish-pypi.yml` |
| Environment name | `pypi` |

### Recuperação de Falha Parcial

Se o upload falhar após publicar um dos artefatos (por exemplo, a wheel foi enviada mas o `.tar.gz` falhou), reexecute apenas o job `publish` da mesma execução no GitHub Actions. A opção `skip-existing: true` reaproveita os artefatos já compilados e conclui o envio pendente.

## Tag e GitHub Release

Após confirmar a publicação no PyPI, crie a tag anotada correspondente e publique a Release no GitHub com o extrato do `CHANGELOG.md`:

```bash
git tag -a v0.1.1 -m "Release v0.1.1"
git push origin v0.1.1
```
