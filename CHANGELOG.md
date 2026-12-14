# Changelog

Todas as mudanças relevantes deste projeto são registradas neste arquivo.

O formato segue o padrão [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/), o versionamento adota o [Versionamento Semântico](https://semver.org/lang/pt-BR/) e as datas das releases correspondem à publicação de cada versão no [PyPI](https://pypi.org/project/bacen-ifdata-scraper/#history).

## [Unreleased]

### Adicionado

- Documentação de comunidade, governança open-source e pesquisa: `CHANGELOG.md`, `CODE_OF_CONDUCT.md`, `CITATION.cff` e `docs/RELEASING.md`.
- Aviso legal de fonte oficial (Lei nº 12.527/2011), independência institucional frente ao BCB e seção de limitações metodológicas para análise do Sistema Financeiro Nacional em `README.md` e `docs/DOMAIN_RULES.md`.
- Documentação da unidade monetária em milhares de dólares americanos (`US$ mil`) para `fato_movimentacao_cambio` e da variável de ambiente `IFDATA_FIREFOX_BINARY`.
- Receitas SQL, anti-patterns e integração documental do leiaute `2025+` em `docs/USAGE.md`, `docs/DATA_CATALOG.md`, `docs/DOMAIN_RULES.md`, `docs/COOKBOOK.md`, `docs/DATA_PIPELINE.md`, `docs/GOLD_LAYER_PROCESS.md`, `llms.txt` e `docs/ai/gold_semantic_model.yaml`.

### Alterado

- Reestruturação completa do `README.md` com início rápido, resumo da cobertura temporal e regulatória do IF.data, mapa de documentação e links adicionais em `[project.urls]` no `pyproject.toml`.
- Atualização de `docs/ARCHITECTURE.md`, `docs/DATA_PIPELINE.md`, `docs/GOLD_LAYER_PROCESS.md` e `docs/USAGE.md` para refletir a arquitetura Medallion, os protocolos internos e a stack atual (`argparse`, Pandas, Polars, DuckDB, dbt, Ruff e Mypy).
- Padronização dos comandos CLI (`uv run python ifdata.py ...`) e da grafia `IF.data` em toda a documentação.

### Corrigido

- Mapeamento invertido de descrição entre `data_base` e `disponibilidades` em `view_balanco_patrimonial_relatorios` (`schema.yml`, `docs/DATA_CATALOG.md` e `docs/ai/gold_semantic_model.yaml`).
- Referência incorreta de data-base final em `docs/DATA_CATALOG.md` (`20260601` corresponde a `2026-06`) e chave composta de `fato_ifdata_2025_campos` (`escopo, relatorio, data_base, linha, ordem_coluna`).
- Definição incompleta da chave surrogada `id_instituicao` em `docs/DATA_PIPELINE.md`, `docs/DATA_CATALOG.md` e `schema.yml` (`MD5` de `codigo_origem` + `tipo_instituicao`).
- Referências desatualizadas a `Pydantic`, `Pandera` e `Fire` na documentação de arquitetura e uso.

## [0.1.0] - 2026-11-25

### Adicionado

- Suporte completo ao leiaute atual do portal IF.data (`2025-03` em diante, Resolução CMN nº 4.966/2021) na coleta, limpeza, tipagem (Polars), carga Silver (`ifdata_2025_campos`) e camada Gold (`fato_ifdata_2025_campos`).
- View conciliada `view_resumo_prudencial_serie` unificando `Ativo Total` e `Patrimônio Líquido` de Conglomerados Prudenciais entre `cosif_ate_2024` e `cosif_desde_2025`.
- Versionamento local de CSVs planos (`--version-local-csv`) com deduplicação por hash SHA-256 e consolidação de séries brutas na camada intermediária (`--consolidate-csv`).
- Download automatizado dos dicionários oficiais de colunas de `2025+` (`--download-dictionaries`) em `docs/dicionario_dados/2025_em_diante/` com `manifesto.json`.
- Documentação analítica estruturada para humanos e agentes de IA: `docs/USAGE.md`, `docs/DATA_CATALOG.md`, `docs/DOMAIN_RULES.md`, `docs/COOKBOOK.md`, `llms.txt` e `docs/ai/gold_semantic_model.yaml`.

### Alterado

- Integração dos dois leiautes (`2000–2024` e `2025+`) na atualização incremental (`--update`) e nas etapas manuais de limpeza, transformação e carga.
- Cobertura dos testes de integração estendida para considerar datas-base de `ifdata_2025_campos` na validação de `dim_tempo`.

## [0.0.6] - 2026-11-24

### Adicionado

- Fluxo de atualização incremental (`--update`) com ledger transacional (`ifdata_control.applied_inputs`) e publicação atômica de releases imutáveis Silver/Gold apontadas por `data/processed/current.json` (`bacen_ifdata.utilities.releases.warehouse_path` e `current_release`).
- Coleta histórica estruturada para o catálogo `relatorios2000a2024` com planejamento, retomada, validação de período/cabeçalho e versionamento dos CSVs brutos com SHA-256.
- Novas flags de operação e auditoria na CLI: `--data-base`, `--repair-raw`, `--refresh`, `--update` e `--audit-coverage`.
- Auditoria somente leitura de cobertura de medidas entre originais e Silver (`measure_coverage.py`).
- Suporte a diretório de dados isolado via `IFDATA_DATA_DIRECTORY` e área temporária `scratch/`.
- Normalização histórica das colunas de carteira de crédito (SCR), inclusão do código `z2` na seed `seed_dim_consolidado`, coluna `tipo_pessoa` em `fato_carteira_credito_produto` e novos testes de reconciliação Silver → Gold no dbt.
- Workflow de publicação automatizada no PyPI via GitHub Actions Trusted Publisher (OIDC) e configuração do `bump-my-version`.

### Alterado

- Padronização dos 40 schemas históricos com validação estrita de colunas obrigatórias, tipagem inteira sem arredondamento e suporte a aliases de cabeçalho, além de substituição transacional por período no `DatabaseService` (DuckDB).
- Anexo da camada Silver no projeto dbt em modo `read_only: true`.

### Corrigido

- Escape de aspas simples em caminhos de CSV na carga DuckDB.
- Aplicação consistente da normalização histórica SCR na carteira de crédito e nos testes de reconciliação dbt.

## [0.0.5] - 2026-04-03

### Adicionado

- Modelo intermediário reutilizável `int_instituicao_enriquecida` consolidando atributos dimensionais das instituições para as views de relatórios.
- Arquivo `.env.example`, carregamento de variáveis via `python-dotenv` no `PipelineManager` e instruções de execução standalone do dbt.

### Alterado

- Seleção explícita de colunas em `dim_instituicao`, `fato_balanco_patrimonial`, `fato_demonstracao_resultado`, `fato_resumo_financeiro` e views de relatórios.

### Corrigido

- Padronização de UTF-8 na execução de subprocessos Python no Windows.
- Mapeamentos `raw_csv_header` nos schemas de Demonstração de Resultado (`income_statement`) e Passivo (`liabilities`).

## [0.0.4] - 2026-03-14

### Adicionado

- Filtros `-i / --institution` e `-r / --report` na CLI e na orquestração das etapas de scraper, cleaner, transformer e loader.
- Preservação do nome histórico reportado (`nome_instituicao_historico`) em `fato_resumo_financeiro`, `fato_balanco_patrimonial`, `fato_demonstracao_resultado` e views de relatórios.
- View analítica `view_instituicoes_historico_nomes` para rastreamento de trocas de razão social (`houve_mudanca_nome`).
- Deduplicação e remoção de linhas vazias no `BaseTransformer` / `TransformerController`, método `drop_table` no `DatabaseService` e testes de qualidade e reconciliação dbt para DRE e resumo financeiro.

### Alterado

- Evolução de `dim_instituicao` para ordenação por `data_base` na seleção final (SCD Tipo 1) e reorganização dos testes de integração.

## [0.0.3] - 2026-02-24

### Adicionado

- Camada analítica Gold em **dbt-duckdb** (`src/bacen_ifdata/data_analytics/`): Star Schema com dimensões (`dim_instituicao`, `dim_tempo`, `dim_localizacao` e dimensões cadastrais/crédito), 10 seeds de domínio, macros (`generate_instituicao_id`, `format_date_id`) e tabelas fato contábeis, prudenciais, de crédito e de câmbio.
- Views analíticas desnormalizadas para BI (`view_resumo_financeiro_relatorios`, `view_balanco_patrimonial_relatorios` e `view_dre_relatorios`) com classificação padronizada `tipo_relatorio_bcb`.
- Flag `-a / --analytics` na CLI, integração de `run_analytics()` no `PipelineManager`, documentação inicial do pipeline (`DATA_PIPELINE.md`, `GOLD_LAYER_PROCESS.md`) e testes de integração ETL e Gold.
- Renomeação automática de colunas a partir de `raw_csv_header` (incluindo listas de aliases) e geração de chaves de lookup no `TransformerController`.

### Corrigido

- Leitura de CSVs com BOM usando codificação `utf-8-sig` no cleaner.
- Separação dos caminhos padrão dos bancos `silver_warehouse.duckdb` e `gold_warehouse.duckdb`.

## [0.0.2] - 2026-02-14

Primeira versão publicada no PyPI.

### Adicionado

- Pipeline ETL completo (Extract, Clean, Transform e Load) para os cinco escopos do portal IF.data: Conglomerados Prudenciais, Conglomerados Financeiros, Conglomerados Financeiros (SCR), Instituições Individuais e Instituições com Operações de Câmbio.
- Scraper automatizado com Selenium (Firefox), `Browser`, `Session`, enums de instituições/relatórios e controle de arquivos já baixados.
- Normalização de CSVs não padronizados (`data_cleaner`), schemas declarativos (`BaseSchema`), transformadores por escopo (`BaseTransformer`, `TransformerController`, `transformer_factory`) e carga em DuckDB (`DatabaseService`, `LoaderController`).
- Arquitetura desacoplada com `Application` (context manager com inicialização preguiçosa do navegador), `Pipeline`, `PipelineManager` e contratos PEP 544 (`SessionProtocol`, `BrowserProtocol`, `PipelineManagerProtocol`).
- Empacotamento moderno com Astral `uv`, layout `src/bacen_ifdata/` e suíte inicial de testes em `pytest`.

[Unreleased]: https://github.com/alexcamargos/bacen-ifdata-scraper/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/alexcamargos/bacen-ifdata-scraper/compare/1525d60...v0.1.0
[0.0.6]: https://github.com/alexcamargos/bacen-ifdata-scraper/compare/e443842...1525d60
[0.0.5]: https://github.com/alexcamargos/bacen-ifdata-scraper/compare/07d1eca...e443842
[0.0.4]: https://github.com/alexcamargos/bacen-ifdata-scraper/compare/d25ab7b...07d1eca
[0.0.3]: https://github.com/alexcamargos/bacen-ifdata-scraper/compare/2fa616e...d25ab7b
[0.0.2]: https://pypi.org/project/bacen-ifdata-scraper/0.0.2/
