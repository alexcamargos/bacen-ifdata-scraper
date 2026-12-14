# Bacen IF.data AutoScraper & Data Manager

[![PyPI](https://img.shields.io/pypi/v/bacen-ifdata-scraper?color=blue)](https://pypi.org/project/bacen-ifdata-scraper/)
[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)
[![dbt](https://img.shields.io/badge/dbt-FF694B?logo=dbt&logoColor=white)](https://www.getdbt.com/)
[![Polars](https://img.shields.io/badge/Polars-000000?logo=polars&logoColor=white)](https://pola.rs/)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://docs.astral.sh/ruff/)

Pipeline ETL e data warehouse analítico local (Medallion em DuckDB + dbt) para coletar, versionar, padronizar e modelar os relatórios públicos de instituições financeiras publicados pelo Banco Central do Brasil no portal [IF.data](https://www3.bcb.gov.br/ifdata/).

O projeto transforma os CSVs trimestrais do IF.data — que possuem múltiplos cabeçalhos, linhas de totais misturadas e mudança estrutural de leiaute em 2025 — em releases imutáveis e auditáveis em DuckDB, prontas para análise financeira, pesquisa econômica, Business Intelligence e consumo por agentes de IA.

## Cobertura dos Dados do Sistema Financeiro Nacional

| Dimensão | Escopo coberto |
| :--- | :--- |
| **Fonte primária** | Banco Central do Brasil — Portal IF.data (histórico `2000–2024` e atual `2025+`) |
| **Horizonte temporal** | `2000-03` a `2026-06` (**106 trimestres** em `dim_tempo`) |
| **Regimes contábeis** | `cosif_ate_2024` (`2000-03`..`2024-12`) e `cosif_desde_2025` (`2025-03`+, Resolução CMN nº 4.966/2021) |
| **Escopos institucionais** | Conglomerados Prudenciais, Conglomerados Financeiros, Conglomerados Financeiros (SCR), Instituições Individuais e Instituições com Operações de Câmbio |
| **Camada Gold (DuckDB)** | 13 dimensões, 14 tabelas fato (incluindo `fato_ifdata_2025_campos`), 5 views analíticas (incluindo `view_resumo_prudencial_serie`), 1 modelo intermediário e 10 seeds de domínio |
| **Unidades padrão** | Valores contábeis e de crédito em `R$ mil`; movimentação de câmbio (`fato_movimentacao_cambio`) em `US$ mil`; índices em fração decimal no histórico (`2000–2024`) e em pontos percentuais em `fato_ifdata_2025_campos` (`2025+`) |

> Antes de agregar valores ou calcular indicadores de rentabilidade, consulte [Regras de Domínio](docs/DOMAIN_RULES.md) para evitar dupla contagem entre escopos institucionais e erros na acumulação semestral da DRE (padrão COSIF).

## Instalação

O projeto requer **Python 3.11+** e utiliza [Astral uv](https://docs.astral.sh/uv/) para gerenciamento de dependências e build.

### Como biblioteca em projetos de análise

Para consumir os módulos Python e resolver o caminho do warehouse Gold publicado:

```bash
uv add bacen-ifdata-scraper
```

> Na versão `0.1.0`, o pacote publicado no PyPI expõe a biblioteca Python `bacen_ifdata`. Para executar a interface de linha de comando (`ifdata.py`) e o projeto dbt localmente, clone o repositório.

### Instalação local completa (CLI, coleta e dbt)

```bash
git clone https://github.com/alexcamargos/bacen-ifdata-scraper.git
cd bacen-ifdata-scraper
uv sync
```

Copie o modelo de variáveis de ambiente antes de executar o dbt em modo standalone:

```bash
cp .env.example .env
```

No Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

> **Requisitos do scraper (`--scraper`):** apenas a etapa de coleta requer o navegador Firefox instalado (o Selenium Manager resolve o GeckoDriver automaticamente; se preferir, mantenha o [GeckoDriver](https://github.com/mozilla/geckodriver/releases) no `PATH` ou defina `IFDATA_FIREFOX_BINARY`). Limpeza, transformação, carga, modelagem dbt e consultas analíticas não abrem navegador.

## Início Rápido

### 1. Coletar, atualizar e publicar uma release Gold testada

```bash
# Instalar dependências do projeto dbt (primeira execução)
uv run dbt deps --project-dir src/bacen_ifdata/data_analytics

# Coletar um trimestre específico (histórico ou 2025+)
uv run python ifdata.py --scraper --data-base 2025-03

# Processar entradas alteradas (histórico + 2025+), rodar testes dbt e atualizar data/processed/current.json
uv run python ifdata.py --update
```

### 2. Consultar o warehouse Gold em Python (DuckDB + Polars)

Use `warehouse_path('gold')` para resolver automaticamente a release ativa apontada em `data/processed/current.json` e abra sempre em modo `read_only=True`:

```python
import duckdb
from bacen_ifdata.utilities.releases import warehouse_path

with duckdb.connect(str(warehouse_path('gold')), read_only=True) as con:
    ranking = con.execute(
        """
        SELECT
            nome_instituicao,
            segmento,
            ROUND(ativo_total / 1e6, 2) AS ativo_total_bi,
            ROUND(patrimonio_liquido / 1e6, 2) AS pl_bi
        FROM view_resumo_financeiro_relatorios
        WHERE id_data = 20241201
          AND tipo_instituicao = 'Conglomerado Prudencial'
        ORDER BY ativo_total DESC NULLS LAST
        LIMIT 10
        """
    ).pl()

print(ranking)
```

Para séries contínuas de `Ativo Total` e `Patrimônio Líquido` de Conglomerados Prudenciais cruzando a transição contábil de 2025 (`cosif_ate_2024` vs `cosif_desde_2025`), consulte `view_resumo_prudencial_serie`:

```sql
SELECT data_base, codigo, instituicao, regime_contabil, ativo_total, patrimonio_liquido
FROM view_resumo_prudencial_serie
WHERE data_base BETWEEN DATE '2024-12-01' AND DATE '2026-06-01'
ORDER BY codigo, data_base;
```

## Visão Geral do Pipeline

O fluxo segue a arquitetura Medallion de forma unidirecional (`raw -> interim -> processed`), preservando os arquivos originais do Banco Central como imutáveis com hash SHA-256 e metadados de origem.

| Etapa | Camada | Ferramentas | Comando CLI |
| :--- | :--- | :--- | :--- |
| **Extração** | Bronze (`data/raw/`) | Selenium (Firefox) + versionamento SHA-256 | `uv run python ifdata.py --scraper` |
| **Limpeza** | Staging (`data/interim/` / `data/processed/`) | Python (parser CSV) | `uv run python ifdata.py --cleaner` |
| **Transformação** | Staging tipado | Pandas (histórico) e Polars (`2025+`) | `uv run python ifdata.py --transformer` |
| **Carga** | Silver (`silver_warehouse.duckdb`) | DuckDB + ledger `ifdata_control.applied_inputs` | `uv run python ifdata.py --loader` |
| **Modelagem** | Gold (`gold_warehouse.duckdb`) | dbt-duckdb (Star Schema + formato longo `2025+`) | `uv run python ifdata.py --analytics` |
| **Atualização atômica** | Silver + Gold (`data/processed/current.json`) | Pipeline incremental + `dbt build` | `uv run python ifdata.py --update` |

Comandos auxiliares frequentes:

```bash
# Verificar republicação de um trimestre e gerar nova release Gold testada
uv run python ifdata.py --refresh --data-base 2026-06 --update

# Versionar CSVs planos locais sem baixar novamente
uv run python ifdata.py --version-local-csv

# Consolidar séries brutas locais por escopo e relatório
uv run python ifdata.py --consolidate-csv

# Baixar dicionários oficiais de colunas de 2025 em diante
uv run python ifdata.py --download-dictionaries

# Auditar cobertura de medidas entre originais e Silver (somente leitura)
uv run python ifdata.py --audit-coverage

# Executar dbt standalone (com .env configurado)
cd src/bacen_ifdata/data_analytics && uv run --env-file ../../../.env dbt build
```

Sem flags de ação, `uv run python ifdata.py` executa limpeza e transformação (`-c -t`). Para referência completa de flags, filtros (`-i`, `-r`), variáveis de ambiente (`IFDATA_DATA_DIRECTORY`) e uso programático da classe `Application`, consulte [docs/USAGE.md](docs/USAGE.md).

## Documentação

A documentação está organizada por perfil de uso, atendendo tanto analistas e desenvolvedores humanos quanto agentes de IA:

| Documento | Finalidade | Público |
| :--- | :--- | :--- |
| [docs/USAGE.md](docs/USAGE.md) | Instalação, referência completa da CLI, API Python, variáveis de ambiente e layout físico de dados. | Usuários e analistas |
| [docs/COOKBOOK.md](docs/COOKBOOK.md) | Receitas SQL (DuckDB) e Python/Polars validadas no warehouse real (histórico e `2025+`) e lista de anti-patterns. | Analistas e IA |
| [docs/DOMAIN_RULES.md](docs/DOMAIN_RULES.md) | Regras contábeis e regulatórias do IF.data: anti-dupla contagem, escalas, DRE semestral, transição 2025+ e limitações. | Analistas e IA |
| [docs/DATA_CATALOG.md](docs/DATA_CATALOG.md) | Inventário completo das 5 views, 14 fatos, 13 dimensões, 1 tabela intermediária e 10 seeds da camada Gold. | Analistas e IA |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Arquitetura de software, padrões de projeto, protocols internos, configuração e extensão do pacote. | Desenvolvedores |
| [docs/DATA_PIPELINE.md](docs/DATA_PIPELINE.md) | Transformação Silver para Gold, modelagem dimensional Kimball e decisões de design em dbt. | Engenheiros de dados |
| [docs/GOLD_LAYER_PROCESS.md](docs/GOLD_LAYER_PROCESS.md) | Fluxo detalhado de construção de dimensões, fatos, unpivot de crédito e testes de reconciliação. | Engenheiros de dados |
| [docs/dicionario_dados/2025_em_diante/README.md](docs/dicionario_dados/2025_em_diante/README.md) | Dicionários oficiais de colunas publicados pelo BCB (`2025+`) e `manifesto.json` com hashes SHA-256. | Todos |
| [docs/RELEASING.md](docs/RELEASING.md) | Fluxo de versionamento, checklist pré-release e publicação automatizada no PyPI via Trusted Publisher. | Mantenedores |
| [llms.txt](llms.txt) | Índice compacto de descoberta e roteamento para LLMs e ferramentas automatizadas. | Agentes de IA |
| [docs/ai/gold_semantic_model.yaml](docs/ai/gold_semantic_model.yaml) | Manifesto semântico estruturado com tabelas, colunas, tipos DuckDB, chaves, domínios e guardrails. | Agentes de IA |

<details>
<summary>Capturas de tela do scraper em execução</summary>

![Execução do scraper no terminal](assets/scraper_running.png)

![Automação do portal IF.data no Firefox](assets/scraper_webdriver.png)

</details>

## Fonte Oficial, Licenciamento e Aviso Legal

- **Origem dos dados:** todos os relatórios processados têm origem pública no portal [IF.data do Banco Central do Brasil](https://www3.bcb.gov.br/ifdata/), divulgado em atendimento à Lei de Acesso à Informação ([Lei nº 12.527/2011](https://www.planalto.gov.br/ccivil_03/_ato2011-2014/2011/lei/l12527.htm)).
- **Independência institucional:** este projeto é uma iniciativa independente de software livre e não possui vínculo oficial, patrocínio ou endosso do Banco Central do Brasil.
- **Uso analítico e limitações:** os dados contábeis e prudenciais refletem exatamente os valores nominais publicados pelo BCB nas respectivas datas-base (sem ajuste inflacionário) e estão sujeitos a retificações retroativas pela autoridade reguladora. Este software e seus artefatos não constituem recomendação de investimento, assessoria financeira ou parecer jurídico/contábil, tampouco substituem demonstrações financeiras auditadas ou normativos oficiais.

## Qualidade, Contribuição e Segurança

O projeto adota verificação estática com `ruff` (incluindo regras `BLE001` e `B014`), checagem de tipos com `mypy`, testes unitários e de integração em `pytest`/`pytest-mock` e testes de reconciliação contábil em `dbt`:

```bash
uv run ruff check .
uv run mypy src/
uv run pytest
```

- **Contribuições:** leia [CONTRIBUTING.md](CONTRIBUTING.md) para preparação de ambiente, padrões de código, convenção de commits e fluxo de pull requests.
- **Conduta:** a participação neste repositório segue o [Código de Conduta](CODE_OF_CONDUCT.md).
- **Segurança:** para relatar vulnerabilidades de forma privada, siga a [Política de Segurança](SECURITY.md).
- **Histórico de versões:** consulte [CHANGELOG.md](CHANGELOG.md).

## Como Citar

Se você utilizar o `bacen-ifdata-scraper` ou o modelo analítico Gold em relatórios técnicos, estudos econômicos ou trabalhos acadêmicos, utilize os metadados em [CITATION.cff](CITATION.cff) ou a referência BibTeX abaixo:

```bibtex
@software{camargos_bacen_ifdata_scraper,
  author  = {Camargos, Alexsander Lopes},
  title   = {Bacen IF.data AutoScraper \& Data Manager},
  url     = {https://github.com/alexcamargos/bacen-ifdata-scraper},
  version = {0.1.0},
  year    = {2026},
  license = {MIT}
}
```

## Licença e Manutenção

Distribuído sob a licença [MIT](LICENSE).

Mantido por **Alexsander Lopes Camargos** — [LinkedIn](https://www.linkedin.com/in/alexcamargos/) · [E-mail](mailto:alexcamargos@gmail.com)
