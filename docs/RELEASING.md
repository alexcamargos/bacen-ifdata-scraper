# Guia de Release e Publicação no PyPI

Este documento descreve o fluxo mantido pelo projeto para versionar releases e publicar distribuições do pacote `bacen-ifdata-scraper` no PyPI.

## Versionamento

O projeto adota [Versionamento Semântico](https://semver.org/lang/pt-BR/) (`MAJOR.MINOR.PATCH`). A versão é mantida em três arquivos sincronizados:

- `[project].version` em [pyproject.toml](../pyproject.toml)
- `MAJOR`, `MINOR` e `MICRO` em [version.py](../src/bacen_ifdata/utilities/version.py)
- `version` em [CITATION.cff](../CITATION.cff)

Para gerar uma nova versão, atualizar `uv.lock`, criar o commit de release e gerar a tag anotada `vX.Y.Z`, use o `bump-my-version` configurado em `pyproject.toml` (com a árvore Git limpa na branch `main`):

```bash
uv run bump-my-version bump patch   # ou minor / major
```

## Checklist Pré-Release

Antes de executar o `bump-my-version` e enviar a release:

1. Atualize [CHANGELOG.md](../CHANGELOG.md), movendo os itens de `[Unreleased]` para a nova seção `[X.Y.Z] - AAAA-MM-DD` com o link de comparação correspondente.
2. Atualize o campo `date-released` em [CITATION.cff](../CITATION.cff) (o campo `version` será atualizado automaticamente pelo `bump-my-version`).
3. Atualize referências de versão em [docs/USAGE.md](USAGE.md), se necessário, e faça o commit dessas alterações preparatórias na `main`.
4. Execute as verificações de qualidade e testes localmente:

   ```bash
   uv run ruff check .
   uv run mypy src/
   uv run pytest
   ```

5. Gere a versão, o commit e a tag anotada:

   ```bash
   uv run bump-my-version bump patch   # ou minor / major
   ```

6. Envie a branch `main` junto com a tag anotada:

   ```bash
   git push origin main --follow-tags
   ```

## Publicação Automatizada no PyPI (Trusted Publisher)

O CI contínuo ([ci.yml](../.github/workflows/ci.yml)) executa `ruff check .` e `pytest` em todo push e pull request para `main`, sem publicar pacotes.

A publicação no PyPI ocorre exclusivamente quando uma tag SemVer (`vX.Y.Z`) é enviada ao repositório, disparando o workflow [publish-pypi.yml](../.github/workflows/publish-pypi.yml) em três estágios encadeados:

1. **`verify` (portão obrigatório):**
   - Valida que a tag segue o padrão `vMAJOR.MINOR.PATCH` e aponta para um commit contido na branch `main`.
   - Confere que a versão da tag coincide com `pyproject.toml`, `src/bacen_ifdata/utilities/version.py` e `CITATION.cff`.
   - Executa `uv sync --locked`, `uv run --locked ruff check .` e `uv run --locked pytest`. Se qualquer etapa falhar, o pipeline é interrompido e nada é empacotado ou publicado.
2. **`build` (`needs: verify`):**
   - Consulta a API JSON do PyPI para verificar se a versão já está publicada (`HTTP 200` encerra sem republicar; `HTTP 404` libera o empacotamento).
   - Gera a wheel (`.whl`) e a distribuição fonte (`.tar.gz`) com `uv build --no-sources`.
3. **`publish` (`needs: build`):**
   - Envia os artefatos ao PyPI usando autenticação OIDC (`pypa/gh-action-pypi-publish`), sem necessidade de token estático no GitHub.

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

## GitHub Release

Após confirmar a publicação no PyPI, crie a Release no GitHub associada à tag `vX.Y.Z` com o extrato correspondente do `CHANGELOG.md`.
