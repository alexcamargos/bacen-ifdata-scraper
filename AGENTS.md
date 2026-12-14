# AGENTS.md — Bacen IF.data AutoScraper & Data Manager

Constituição operacional para agentes de IA e contribuidores trabalhando em `bacen-ifdata-scraper`.

## Stack e Arquitetura Real

- **Linguagem e ambiente:** Python `3.11+` (`pyproject.toml`, ambiente local validado em `3.12.12`) gerenciado exclusivamente com Astral `uv` (`uv_build`, pacote `bacen_ifdata` em `src/bacen_ifdata/`).
- **Pipeline ETL + Analytics (Medallion):**
  - `src/bacen_ifdata/scraper/` — coleta Selenium (Firefox) nos portais histórico (`2000–2024`) e atual (`2025+`), download de dicionários oficiais e armazenamento imutável em `data/raw/` com hash SHA-256.
  - `src/bacen_ifdata/data_cleaner/` — limpeza de cabeçalhos hierárquicos e linhas de totais no histórico (`processing.py`) e normalização do leiaute atual (`current.py`).
  - `src/bacen_ifdata/data_transformer/` — tipagem histórica com Pandas + `BaseSchema` (`schemas/<escopo>/`) e formato longo em Polars para `2025+` (`current.py`).
  - `src/bacen_ifdata/data_loader/` — persistência DuckDB na camada Silver (`data/interim/`) e controle transacional em `ifdata_control.applied_inputs`.
  - `src/bacen_ifdata/data_analytics/` — projeto `dbt-duckdb` (`bacen_ifdata_analytics`) que lê a Silver em `read_only: true` e materializa o Gold Star Schema + `fato_ifdata_2025_campos` em `data/processed/`.
  - `src/bacen_ifdata/updates.py` e `src/bacen_ifdata/utilities/releases.py` — atualização incremental (`--update`) com releases imutáveis e ponteiro atômico em `data/processed/current.json`.
- **Composition Root e contratos:** `Application` (`src/bacen_ifdata/application.py`) concentra a fiação de `PipelineManager`, `Pipeline` e `Session` sob `Protocol` (PEP 544) em `src/bacen_ifdata/interfaces/`. A inicialização do Firefox é preguiçosa e só ocorre quando `run_scraper()` acessa `pipeline.session`.
- **Entrypoints:**
  - CLI principal: `ifdata.py` (`uv run python ifdata.py ...`).
  - Biblioteca Python: `src/bacen_ifdata/__init__.py` e `bacen_ifdata.utilities.releases.warehouse_path('gold')`.
  - Projeto dbt standalone: `src/bacen_ifdata/data_analytics/dbt_project.yml` e `profiles.yml`.

## Comandos Determinísticos Verificados (Ordem da Fase 5 `VERIFY`)

| Portão | Comando | Status Verificado |
| :--- | :--- | :--- |
| Import / CLI | `uv run python ifdata.py --version` | Passando (`exit 0`, `ifdata 0.1.0`) |
| Tipos | `uv run mypy src/` | Passando (`exit 0`, 110 arquivos) |
| Lint (código) | `uv run ruff check src tests ifdata.py` | Passando (`exit 0`) |
| Lint (repo inteiro) | `uv run ruff check .` | Falhando (`exit 1`, 56 apontamentos concentrados em `notebooks/*.ipynb`) |
| Formatação | `uv run ruff format --check .` | Divergente (`exit 1`): o projeto mantém aspas simples (`[tool.black] skip-string-normalization = true`) |
| Testes | `uv run pytest -q --no-cov` | Passando (`exit 0`, 232 testes em ~34s) |
| Testes com cobertura | `uv run pytest` | Configurado em `pyproject.toml` (`--cov=bacen_ifdata`, gera `htmlcov/` e `coverage.xml`) |
| Build Gold (dbt) | `cd src/bacen_ifdata/data_analytics && uv run --env-file ../../../.env dbt build` | Condicional: exige `.env` (`SILVER_DB_PATH`, `GOLD_DB_PATH`) e banco Silver local |

- **Limiar de cobertura alvo (novas fatias SDD):** `>= 80%` na fatia implementada.
- **Atenção ao hook `pre-push`:** `.pre-commit-config.yaml` executa `uv run --locked ruff check .` e `uv run --locked pytest`. Enquanto `notebooks/*.ipynb` tiver apontamentos do Ruff (incluindo f-strings Python 3.12 contra `target-version = "py311"`), o hook global falhará no `git push` se os notebooks não forem corrigidos ou excluídos em `[tool.ruff]`.
- **Dependência `mypy`:** `[tool.mypy]` está configurado em `pyproject.toml` e validado no ambiente atual, mas `mypy` ainda não consta explicitamente em `[dependency-groups] dev`.

## Padrões de Código, Tipagem e Testes

- **Python 3.11+:** seguir PEP 8, tipagem estática obrigatória, agrupamento padrão de imports (`stdlib`, terceiros, locais), largura máxima de 120 caracteres e docstrings no estilo Google (omitir seções vazias `Args`/`Returns`/`Raises`).
- **Aspas e formatação:** respeitar o estilo vigente de aspas simples (`[tool.black] skip-string-normalization = true`). Não executar `ruff format` amplo sobre arquivos fora do escopo da alteração.
- **Dependências:** usar exclusivamente `uv` (`uv add`, `uv sync --locked`, `uv run`). Não usar `pip` puro nem editar `requirements.txt` sem alinhar com `pyproject.toml` e `uv.lock`.
- **Tratamento de exceções:** proibido `except:`, `except Exception` e `except BaseException` (`BLE001` e `B014` ativos no Ruff). Capturar exceções específicas do domínio e registrar via `loguru` ou propagar com contexto.
- **Testes:** escrever apenas funções `pytest` com fixtures nativas e `pytest-mock` (`mocker`). Proibido `unittest`, `unittest.TestCase` ou `unittest.mock`.
- **Isolamento de dados sintéticos:** fixtures, stubs e CSVs sintéticos são permitidos apenas em `tests/`. Produção, pipelines e análises devem usar exclusivamente dados reais e oficiais do Banco Central (IF.data). Testes em `tests/integration/` que dependem de dados locais são pulados automaticamente quando os artefatos não existem.
- **Fronteiras arquiteturais:** manter contratos em `src/bacen_ifdata/interfaces/` independentes de implementações concretas e concentrar a injeção de dependências no Composition Root (`src/bacen_ifdata/application.py`).

## Regras de Dados, Domínio e Camada Gold

Antes de gerar SQL, alterar schemas ou modificar modelos dbt, consulte `llms.txt`, `docs/DOMAIN_RULES.md` e `docs/ai/gold_semantic_model.yaml`:

1. **Abertura segura do DuckDB:** em consultas e análises, resolva o caminho via `bacen_ifdata.utilities.releases.warehouse_path('gold')` e abra com `duckdb.connect(str(path), read_only=True)`.
2. **Imutabilidade Bronze:** preserve `data/raw/`, hashes SHA-256 e metadados de origem; registre republicações como novas versões mantendo o fluxo `data/raw/` -> `data/interim/` -> `data/processed/`.
3. **Dois regimes contábeis:** `2000-03`..`2024-12` (`cosif_ate_2024`, 13 tabelas fato + 4 views históricas) e `2025-03`+ (`cosif_desde_2025`, Resolução CMN nº 4.966/2021, formato longo em `fato_ifdata_2025_campos`). Para série contínua prudencial de Ativo Total e PL (`2014-03`..`2026-06`), use `view_resumo_prudencial_serie` preservando `regime_contabil`.
4. **Filtro obrigatório de escopo:** nunca agregue tabelas históricas sem filtrar `tipo_instituicao` (nota: `'Instituicao Individual'` não tem cedilha nem acento). Em `fato_ifdata_2025_campos`, filtre sempre `escopo`, `relatorio` e `campo_original`.
5. **Unidades e percentuais:** valores contábeis, prudenciais e de crédito estão em `R$ mil`; câmbio (`fato_movimentacao_cambio`) está em `US$ mil`. Percentuais históricos estão em fração decimal (`0.1651` = 16,51%), enquanto em `fato_ifdata_2025_campos` (`formato_valor = 'percentual'`) já estão em pontos percentuais (`16.51` = 16,51%).
6. **DRE acumulada semestralmente (COSIF):** março (`03`) e setembro (`09`) acumulam 3 meses; junho (`06`) e dezembro (`12`) acumulam 6 meses. Valor anual = `06 + 12`.
7. **Sincronização documental obrigatória:** qualquer mudança em tabelas, colunas, unidades ou cálculos da camada Gold exige atualização conjunta de `docs/DATA_CATALOG.md`, `docs/DOMAIN_RULES.md`, `docs/ai/gold_semantic_model.yaml` e `CHANGELOG.md`.

## Zonas Frágeis e Pontos de Atenção

- `src/bacen_ifdata/data_transformer/schemas/`: mapeamentos estritos de cabeçalhos compostos do Bacen (vários arquivos superam 400–600 linhas). Validar qualquer ajuste com `uv run pytest tests/data_transformer/schemas/`.
- `src/bacen_ifdata/updates.py` e `src/bacen_ifdata/utilities/releases.py`: ledger transacional e publicação atômica (`current.json`). Validar com `uv run pytest tests/integration/test_incremental_update.py tests/integration/test_gold_publication.py`.
- `src/bacen_ifdata/scraper/`: dependente do portal IF.data, validação de data-base/cabeçalho e Firefox/GeckoDriver (`IFDATA_FIREFOX_BINARY`). Não disparar coleta real contra o BCB durante testes automatizados; usar `tests/scraper/` com mocks.
- `src/bacen_ifdata/data_analytics/`: modelos SQL acoplados à base Silver anexada em `read_only: true` e aos 9 testes SQL de reconciliação; mudanças envolvendo os dois leiautes devem ser validadas em ao menos uma data-base até `2024` e outra a partir de `2025`.
- `notebooks/*.ipynb`: possuem 56 avisos de lint no Ruff atual (`notebooks/summary_prudential_conglomerates.ipynb` contém f-strings incompatíveis com Python 3.11).

## Git, Higiene e Publicação

- **Commits atômicos:** agrupar 1 a 2 arquivos coesos por commit em Conventional Commits (pt-BR, modo imperativo): `<tipo>(<escopo>): <descrição>` com tipos `feat`, `fix`, `test`, `docs`, `chore`, `refactor`, `perf`, `ci` e `data`.
- **Arquivos proibidos no Git:** `data/`, `scratch/`, `.env`, credenciais, `.coverage`, `coverage.xml`, `htmlcov/`, `dist/`, caches (`.mypy_cache/`, `.pytest_cache/`, `.ruff_cache/`). Experimentos e scripts descartáveis ficam em `scratch/`.
- **Sem `git push` automático:** nunca executar `git push` sem pedido explícito. Push na branch `main` aciona `.github/workflows/publish-pypi.yml` e publica automaticamente no PyPI se a versão em `pyproject.toml` ainda não existir lá.

## Regras Preventivas e Fluxo SDD

- Executar alterações em fatias verticais atômicas e testáveis; nunca misturar refatorações amplas fora do escopo pedido.
- Não alterar comportamento observado sem testes automatizados cobrindo o contrato antes e depois da edição.
- Este repositório ainda não possui `docs/spec.md` nem `docs/tasks.md`. Antes de executar ciclos completos da `sdd-pipeline`, conduza o bootstrap inicial com `sdd-onboarding` (ou crie ambos os artefatos) para aprovar o `preflight`.

## Referências do Repositório

- `README.md` — visão geral, instalação e cobertura do dataset.
- `CONTRIBUTING.md` — fluxo de contribuição, validação local e PRs.
- `llms.txt` — roteamento rápido e regras obrigatórias para consultas SQL na camada Gold.
- `docs/ARCHITECTURE.md` — componentes, padrões de projeto e guia de extensão.
- `docs/DATA_PIPELINE.md` e `docs/GOLD_LAYER_PROCESS.md` — transformação Silver -> Gold em dbt.
- `docs/DOMAIN_RULES.md`, `docs/DATA_CATALOG.md` e `docs/COOKBOOK.md` — regras contábeis, catálogo e consultas validadas.
- `docs/USAGE.md` — referência completa da CLI `ifdata.py` e uso programático.
- `docs/ai/gold_semantic_model.yaml` — manifesto semântico estruturado da camada Gold.
