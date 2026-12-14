# Arquitetura do Sistema

Este documento descreve a arquitetura de software, os padrões de projeto, os contratos internos e a organização dos módulos do **Bacen IF.data AutoScraper & Data Manager**. Destina-se a desenvolvedores que mantêm o pipeline ou estendem o suporte a novos relatórios e modelos analíticos.

Para diretrizes de ambiente, padrões de código, testes e envio de pull requests, consulte [CONTRIBUTING.md](../CONTRIBUTING.md).

## Visão Geral

O sistema implementa um pipeline **ETL + Analytics** unidirecional em arquitetura Medallion (`raw -> interim -> processed`) para os dois portais públicos do IF.data do Banco Central do Brasil (histórico `2000–2024` e leiaute atual `2025+` sob a Resolução CMN nº 4.966/2021):

| Etapa | Camada | Responsabilidade |
| :--- | :--- | :--- |
| **Extract (`scraper`)** | Bronze (`data/raw/`) | Coleta automatizada via Selenium (Firefox), validação de cabeçalho/data-base, versionamento imutável com hash SHA-256 e download dos dicionários oficiais (`2025+`). |
| **Clean (`data_cleaner`)** | Staging | Remoção de cabeçalhos compostos, linhas de resumo e normalização estrutural dos CSVs (histórico e leiaute atual). |
| **Transform (`data_transformer`)** | Staging tipado | Aplicação de schemas de domínio (`BaseSchema` + Pandas no histórico) e tipagem colunar/formato longo (Polars em `2025+`). |
| **Load (`data_loader`)** | Silver (`silver_warehouse.duckdb`) | Persistência normalizada no DuckDB e controle de ledger transacional em `ifdata_control.applied_inputs`. |
| **Analytics (`data_analytics`)** | Gold (`gold_warehouse.duckdb`) | Modelagem dimensional Star Schema (Kimball), tabela longa `fato_ifdata_2025_campos`, views analíticas e testes de reconciliação via dbt-duckdb. |
| **Release (`updates` / `releases`)** | Publicação atômica | Orquestração incremental (`--update`) gerando pares imutáveis Silver/Gold e atualizando o ponteiro `data/processed/current.json`. |

## Stack Tecnológica

| Componente | Versão mínima | Papel na arquitetura |
| :--- | :--- | :--- |
| Python | `3.11+` | Linguagem principal (`StrEnum`, `Protocol`, `dataclass`, tipagem nativa) |
| Astral `uv` / `uv_build` | `0.9.18+` | Gerenciamento de dependências, ambiente virtual e empacotamento |
| `argparse` (stdlib) | — | Interface de linha de comando em `ifdata.py` |
| Selenium | `>=4.16` | Automação do Firefox (via Selenium Manager ou GeckoDriver) |
| Pandas | `>=2.2` | Normalização e tipagem do pipeline histórico (`2000–2024`) |
| Polars + PyArrow | `>=1.32` / `>=21.0` | Transformação do leiaute atual (`2025+`) e leitura analítica |
| DuckDB | `>=1.1` | Motor analítico in-process para Silver e Gold |
| `dbt-duckdb` | `>=1.10` | Transformação SQL declarativa, seeds e testes de reconciliação |
| Loguru | `>=0.7` | Logging estruturado das etapas do pipeline |
| Ruff / Mypy / Pytest | dev | Lint (`BLE001`, `B014`), verificação de tipos e suíte de testes (`pytest-mock`) |

## Arquitetura de Componentes

```mermaid
flowchart TB
    subgraph entry["Entrada"]
        CLI["ifdata.py (CLI argparse)"]
    end

    subgraph app["Camada de Aplicação"]
        APP["Application (Context Manager / Composition Root)"]
        PM["PipelineManager (Orquestrador)"]
        PIPE["Pipeline (Executor de Etapas)"]
        UPD["updates.py (Atualização Incremental e Release)"]
        APP --> PM --> PIPE
        PM --> UPD
    end

    subgraph subs["Subsistemas"]
        SCR["scraper (Selenium + Storage SHA-256)"]
        CLN["data_cleaner (Histórico + 2025+)"]
        TRF["data_transformer (BaseSchema / Pandas / Polars)"]
        LDR["data_loader (DuckDB Silver + Ledger)"]
        ANA["data_analytics (dbt-duckdb Gold)"]
    end

    subgraph infra["Infraestrutura e Contratos"]
        IFACE["interfaces (Protocols PEP 544)"]
        SESSION["Session + Browser"]
        CONFIG["Config (configurations.py)"]
        REL["releases.py (current.json)"]
    end

    CLI --> APP
    PIPE --> SCR & CLN & TRF & LDR
    PM --> ANA
    UPD --> CLN & TRF & LDR & ANA & REL
    SCR --> SESSION
    APP -.->|"Lazy Init"| SESSION
    PM -.-> IFACE
    PIPE -.-> IFACE
    SUBS_CFG["Configurações"] -.-> CONFIG
```

## Padrões de Projeto

| Padrão | Aplicação | Módulo principal |
| :--- | :--- | :--- |
| **Composition Root / Factory** | Construção centralizada de `TransformerController`, `Pipeline`, `PipelineManager` e `Session` | `application.py`, `data_transformer/transformer_factory.py` |
| **Context Manager** | Garantia de encerramento do navegador e limpeza do diretório temporário de downloads | `application.py` |
| **Lazy Initialization** | O Firefox e a `Session` só são iniciados quando `run_scraper()` acessa `pipeline.session` | `application.py`, `pipeline.py` |
| **Protocol (PEP 544 / DIP)** | Inversão de dependência entre CLI, orquestrador, sessão e schemas, facilitando testes com mocks | `interfaces/`, `data_transformer/schemas/interfaces.py` |
| **Strategy** | Transformadores especializados por escopo institucional com herança de `BaseTransformer` | `data_transformer/transformers/` |
| **Registry** | Mapeamento declarativo entre `InstitutionType`, enums de relatórios e classes de schema | `scraper/reports.py`, `data_transformer/schemas/mapper.py` |
| **Atomic Release Pointer** | Publicação de bancos imutáveis por release e troca atômica via `data/processed/current.json` | `updates.py`, `utilities/releases.py` |

### Inicialização Preguiçosa do Navegador

O navegador Firefox só é aberto sob demanda quando o scraper é efetivamente acionado:

```python
# src/bacen_ifdata/application.py
def _get_session(self) -> SessionProtocol:
    if self._session is None:
        self._session = self._initialize_session()
    return self._session
```

Com isso, comandos de limpeza, transformação, carga, modelagem dbt, atualização incremental (`--update`) e auditoria (`--audit-coverage`) rodam sem iniciar o WebDriver.

```mermaid
sequenceDiagram
    participant User as Usuário
    participant CLI as "ifdata.py"
    participant App as Application
    participant PM as PipelineManager
    participant Session
    participant Browser

    User->>CLI: uv run python ifdata.py -t
    CLI->>App: __enter__()
    Note over App: Navegador não é iniciado
    App->>PM: PipelineManager(pipeline)
    CLI->>PM: run_transformer()
    PM-->>CLI: Concluído sem abrir Firefox

    User->>CLI: uv run python ifdata.py -s --data-base 2025-03
    CLI->>App: __enter__()
    CLI->>PM: run_scraper(data_base="2025-03")
    PM->>Session: pipeline.session
    Note over App: Inicialização sob demanda
    App->>Browser: initialize_webdriver(download_dir)
    Session->>Browser: open(url)
    Browser-->>PM: Sessão pronta
```

## Estrutura do Repositório

```text
bacen-ifdata-scraper/
├── ifdata.py                         # Ponto de entrada CLI (argparse)
├── pyproject.toml                    # Metadados PEP 621, dependências, Ruff, Mypy e Pytest
├── uv.lock                           # Lockfile reproduzível
├── .env.example                      # Variáveis de ambiente esperadas
├── llms.txt                          # Índice de descoberta para agentes de IA
├── data/                             # Camadas Medallion (gitignored)
│   ├── raw/                          # Bronze: CSVs originais versionados com SHA-256
│   ├── interim/                      # Staging (ifdata_2025, consolidated) e releases Silver
│   └── processed/                    # Releases Gold e ponteiro current.json
├── src/bacen_ifdata/
│   ├── __init__.py                   # Exporta Pipeline
│   ├── application.py                # Composition Root e Context Manager
│   ├── manager.py                    # PipelineManager (orquestração de etapas)
│   ├── pipeline.py                   # Pipeline (execução das etapas ETL)
│   ├── updates.py                    # Atualização incremental com ledger e publicação atômica
│   ├── measure_coverage.py           # Auditoria somente leitura de cobertura de medidas
│   ├── interfaces/                   # Protocols PEP 544 (SessionProtocol, PipelineManagerProtocol)
│   ├── main/                         # Runners por etapa (scraper, cleaner, transformer, loader)
│   ├── scraper/                      # Coleta Selenium, catálogos 2000–2024 e 2025+, storage, dicionários
│   ├── data_cleaner/                 # Limpeza histórica (processing.py) e atual (current.py)
│   ├── data_transformer/             # Controller, factory, schemas por escopo, transformers e current.py
│   ├── data_loader/                  # Controller, storage DuckDB e carga 2025+ (current.py)
│   ├── data_analytics/               # Projeto dbt (models/silver, models/gold, seeds, macros, tests)
│   └── utilities/                    # Config, releases.py, csv_loader, regiões, versão
├── tests/                            # Suíte pytest (unitários, schemas, scraper e integração)
├── docs/                             # Documentação técnica, catálogo, regras de domínio e dicionários BCB
└── scratch/                          # Área temporária descartável (gitignored)
```

## Subsistemas

### Scraper (`src/bacen_ifdata/scraper/`)

Automatiza a coleta nos dois catálogos do portal IF.data (`relatorios2000a2024` e `relatorios2025a2030`) e gerencia o armazenamento Bronze imutável:

| Módulo / Pacote | Responsabilidade |
| :--- | :--- |
| `institutions.py` | Enum `InstitutionType` com os 5 escopos institucionais |
| `reports.py` | Enums de relatórios e registros `REPORTS` e `CURRENT_ONLY_REPORTS` |
| `catalog.py` / `historical_collection.py` / `historical_export.py` | Resolução de datas-base e exportação nos catálogos |
| `session.py` / `interfaces/` / `utils.py` | Sessão Selenium, `Browser`, `initialize_webdriver` (Selenium Manager / `IFDATA_FIREFOX_BINARY`) |
| `storage/` | Validação de CSV, versionamento com SHA-256, `local_versioning.py` e `consolidation.py` |
| `dictionaries.py` | Download e manifesto SHA-256 dos dicionários oficiais de colunas (`2025+`) |

### Cleaner (`src/bacen_ifdata/data_cleaner/`)

- `processing.py`: corrige CSVs históricos do Bacen com múltiplos cabeçalhos hierárquicos, colunas vazias e linhas de totais/rodapé.
- `current.py`: normaliza CSVs do leiaute atual (`2025+`) preservando os nomes exatos das colunas publicadas e os valores originais.

### Transformer (`src/bacen_ifdata/data_transformer/`)

- **Histórico (`2000–2024`):** `TransformerController` usa `BaseSchema` (subclasses em `schemas/<escopo>/`) e `BaseTransformer` (Pandas) para validar colunas obrigatórias, mapear cabeçalhos compostos e aplicar conversões de tipo (`numeric`, `percentage`, `date`, `categorical`, `text`, `integer`).
- **Atual (`2025+`):** `current.py` usa Polars para transformar cada relatório no formato longo normalizado (preservando `valor_original`, convertendo `valor_numerico` em `DECIMAL(38,8)` e sinalizando `formato_valor = 'percentual'` quando aplicável).

### Loader (`src/bacen_ifdata/data_loader/`)

- `storage.py` (`DatabaseService`) e `controller.py`: criam e carregam as tabelas Silver em DuckDB.
- `current.py`: substitui partições de `ifdata_2025_campos` por escopo, relatório e data-base.

### Analytics (`src/bacen_ifdata/data_analytics/`)

Projeto dbt-duckdb que lê o banco Silver em modo `read_only: true` (via `attach` no `profiles.yml`) e materializa as 13 dimensões, 14 fatos, 1 tabela intermediária, 5 views analíticas e 10 seeds da camada Gold, validados por testes de schema e 9 testes SQL de reconciliação. Veja detalhes em [DATA_PIPELINE.md](DATA_PIPELINE.md) e [GOLD_LAYER_PROCESS.md](GOLD_LAYER_PROCESS.md).

## Contratos e Protocols (`src/bacen_ifdata/interfaces/`)

O projeto utiliza `typing.Protocol` (PEP 544) para desacoplar orquestração de infraestrutura:

```python
class SessionProtocol(Protocol):
    def open(self) -> None: ...
    def cleanup(self) -> None: ...
    def get_data_bases(self) -> list[str]: ...
    def download_reports(self, data_base: str, institution_type: str, report_type: str) -> Path: ...
    def export_historical_report(self, target: HistoricalReport, *, fresh: bool = False) -> bytes: ...


class PipelineManagerProtocol(Protocol):
    def run_scraper(
        self,
        institution: str | None = None,
        report: str | None = None,
        *,
        data_base: str | None = None,
        repair_raw: bool = False,
        refresh: bool = False,
    ) -> None: ...
    def run_csv_consolidation(self, institution: str | None = None, report: str | None = None) -> None: ...
    def run_cleaner(self, institution: str | None = None, report: str | None = None) -> None: ...
    def run_transformer(self, institution: str | None = None, report: str | None = None) -> None: ...
    def run_loader(self, institution: str | None = None, report: str | None = None) -> None: ...
    def run_analytics(self) -> None: ...
    def run_update(self) -> None: ...
```

## Configuração Centralizada (`src/bacen_ifdata/utilities/configurations.py`)

Todos os caminhos e URLs são derivados uma única vez na dataclass imutável `Config`:

- **Fontes:** `URL` (`index2024.html`), `HISTORICAL_CATALOG` (`relatorios2000a2024`), `HISTORICAL_END` (`2024-12`), `CURRENT_URL` (`https://www3.bcb.gov.br/ifdata/`) e `CURRENT_CATALOG` (`relatorios2025a2030`).
- **Diretórios:** `DATA_DIRECTORY` respeita `IFDATA_DATA_DIRECTORY` (com fallback para `<raiz>/data`). Quando `IFDATA_DATA_DIRECTORY` aponta para um diretório externo (`_ISOLATED_DATA = True`), artefatos intermediários ficam automaticamente segregados em `interim/cleaned`, `interim/typed`, `interim/silver_warehouse.duckdb` e `processed/gold_warehouse.duckdb`.
- **Resolução de releases:** `bacen_ifdata.utilities.releases.warehouse_path('gold')` e `current_release(...)` leem `data/processed/current.json` com retry de lock de arquivo e validação de que os caminhos resolvidos permanecem dentro da raiz de dados.

## Estendendo o Pipeline

### Adicionar um novo relatório histórico

1. Registre o membro no enum correspondente em `src/bacen_ifdata/scraper/reports.py` (ou em `CURRENT_ONLY_REPORTS` caso exista apenas a partir de 2025).
2. Crie a classe de schema herdando de `BaseSchema` em `src/bacen_ifdata/data_transformer/schemas/<escopo>/` e registre-a em `schemas/mapper.py`.
3. Adicione o `source` correspondente em `src/bacen_ifdata/data_analytics/models/silver/sources.yml` e atualize os modelos Gold/reconciliação, se aplicável.
4. Adicione testes unitários de schema/transformação em `tests/data_transformer/` e atualize [DATA_CATALOG.md](DATA_CATALOG.md) e [gold_semantic_model.yaml](ai/gold_semantic_model.yaml).

### Adicionar um novo escopo institucional

1. Inclua o escopo em `InstitutionType` (`src/bacen_ifdata/scraper/institutions.py`).
2. Mapeie seus relatórios em `REPORTS` (`src/bacen_ifdata/scraper/reports.py`).
3. Crie o pacote de schemas e registre o transformador correspondente em `src/bacen_ifdata/data_transformer/transformer_factory.py`.
4. Atualize `dim_instituicao.sql`, os modelos fato impactados e [DOMAIN_RULES.md](DOMAIN_RULES.md).

## Referências

- [Portal IF.data — Banco Central do Brasil](https://www3.bcb.gov.br/ifdata/)
- [Resolução CMN nº 4.966/2021 (Novo COSIF)](https://www.bcb.gov.br/estabilidadefinanceira/exibenormativo?numero=4966&tipo=RESOLU%C3%87%C3%83O+CMN)
- [DuckDB Documentation](https://duckdb.org/docs/)
- [dbt-duckdb Documentation](https://docs.getdbt.com/docs/core/connect-data-platform/duckdb-setup)
- [Polars User Guide](https://docs.pola.rs/)
