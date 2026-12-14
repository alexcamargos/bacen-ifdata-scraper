# Pipeline de Transformação de Dados (Silver para Gold)

Este documento descreve a engenharia de dados que transforma as tabelas normalizadas da Camada Silver (`silver_warehouse.duckdb`) no modelo analítico da Camada Gold (`gold_warehouse.duckdb`) via **dbt-duckdb**.

## Visão Geral

Os relatórios originais do IF.data variam por tipo de instituição, período histórico e regime contábil. O pipeline Silver → Gold consolida os dados em duas estruturas complementares no mesmo banco DuckDB:

1. **Star Schema dimensional (metodologia Kimball) para o regime histórico (`2000–2024`, `cosif_ate_2024`):** 13 dimensões compartilhadas, 13 tabelas fato, 1 modelo intermediário (`int_instituicao_enriquecida`), 4 views desnormalizadas de relatórios e 10 seeds de domínio.
2. **Formato longo fiel ao leiaute publicado para o regime atual (`2025+`, `cosif_desde_2025` — Resolução CMN nº 4.966/2021):** tabela `fato_ifdata_2025_campos` integrada à `dim_tempo` e view conciliada `view_resumo_prudencial_serie` (`2014-03` a `2026-06`).

### Arquitetura de Camadas

| Camada | Artefato | Conteúdo |
| :--- | :--- | :--- |
| **Silver** | `data/interim/releases/<release-id>/silver_warehouse.duckdb` | Tabelas espelho dos relatórios históricos limpos e tipados (`2000–2024`), tabela `ifdata_2025_campos` (`2025+`) e tabela de controle/ledger `ifdata_control.applied_inputs`. |
| **Gold** | `data/processed/releases/<release-id>/gold_warehouse.duckdb` | 13 dimensões, 14 fatos (incluindo `fato_ifdata_2025_campos`), 5 views analíticas (incluindo `view_resumo_prudencial_serie`), 1 modelo intermediário e 10 seeds de domínio. |

A release ativa é apontada por `data/processed/current.json` e resolvida em Python por `bacen_ifdata.utilities.releases.warehouse_path('gold')`. Para operação do pipeline, variáveis de ambiente e consumo analítico, consulte [Guia de Uso](USAGE.md), [Catálogo de Dados](DATA_CATALOG.md), [Regras de Domínio](DOMAIN_RULES.md) e [Cookbook de Consultas](COOKBOOK.md).

## Modelagem Dimensional (Gold Layer)

> Para o passo a passo interno de geração de dimensões, unpivot de crédito e lista dos testes de reconciliação, consulte [Processo de Geração da Camada Gold](GOLD_LAYER_PROCESS.md).

### Diagrama Conceitual

```mermaid
erDiagram
    FATO_BALANCO_PATRIMONIAL }|..|| DIM_INSTITUICAO : "refere-se a"
    FATO_BALANCO_PATRIMONIAL }|..|| DIM_TEMPO : "ocorre em"
    FATO_CARTEIRA_CREDITO_PRODUTO }|..|| DIM_INSTITUICAO : "refere-se a"
    FATO_CARTEIRA_CREDITO_PRODUTO }|..|| DIM_TEMPO : "ocorre em"
    FATO_CARTEIRA_CREDITO_PRODUTO }|..|| DIM_PRODUTO_CREDITO : "classificado por"
    FATO_CARTEIRA_CREDITO_PRODUTO }|..|| DIM_FAIXA_VENCIMENTO : "vence em"
    FATO_RISCO_CREDITO }|..|| DIM_INSTITUICAO : "refere-se a"
    FATO_RISCO_CREDITO }|..|| DIM_TEMPO : "ocorre em"
    FATO_RISCO_CREDITO }|..|| DIM_RISCO : "classificado em"
    FATO_IFDATA_2025_CAMPOS }|..|| DIM_TEMPO : "ocorre em"

    DIM_INSTITUICAO {
        varchar id_instituicao PK
        bigint codigo_origem
        varchar nome
        varchar tipo_instituicao
        varchar tipo_relatorio_bcb
    }

    DIM_TEMPO {
        int id_data PK
        date data
        int ano
        int trimestre
        int mes
    }

    FATO_BALANCO_PATRIMONIAL {
        varchar id_instituicao FK
        int id_data FK
        double ativo_total
        double patrimonio_liquido
        double captacoes
    }

    FATO_IFDATA_2025_CAMPOS {
        int id_data FK
        varchar escopo
        varchar relatorio
        varchar campo_original
        decimal valor_numerico
    }
```

### Decisões de Design

#### 1. Unificação de Instituições e Chave Surrogada (`dim_instituicao`)

Os relatórios do IF.data publicam a mesma instituição sob diferentes visões de consolidação (Conglomerado Prudencial, Conglomerado Financeiro, Instituições Individuais e Câmbio).

- **Chave surrogada composta (`id_instituicao`):** gerada pela macro `generate_instituicao_id('codigo_origem', 'tipo_instituicao')` como `md5(cast(cast(codigo_origem as bigint) as varchar) || tipo_instituicao)`. Incluir `tipo_instituicao` evita colisões entre visões distintas do mesmo código BCB.
- **SCD Tipo 1 com preservação histórica nos fatos:** `dim_instituicao` mantém o registro mais recente e completo da instituição via `QUALIFY row_number() OVER (PARTITION BY id_instituicao ORDER BY data_base DESC, ...)` enquanto as tabelas fato contábeis preservam `nome_instituicao_historico` em cada data-base.

#### 2. Dimensão Temporal Numérica (`dim_tempo`)

Em vez de depender apenas de datas textuais, `dim_tempo` expõe chave inteira `id_data` no formato `YYYYMMDD` (sempre dia `01` do mês de encerramento do trimestre: `03`, `06`, `09` ou `12`) acompanhada da coluna `data` (`DATE`) e de atributos pré-calculados (`ano`, `trimestre`, `mes`). As datas são coletadas tanto das tabelas históricas quanto de `ifdata_2025_campos`.

#### 3. Balanço Patrimonial Unificado (`fato_balanco_patrimonial`)

Os relatórios originais do Bacen separam Ativo e Passivo em arquivos distintos. O modelo Gold realiza `FULL OUTER JOIN` por `id_instituicao` e `id_data`, usando `COALESCE` nas chaves para preservar registros mesmo quando apenas um dos lados do balanço está presente em determinado trimestre.

#### 4. Separação Metodológica para 2025 em Diante (`fato_ifdata_2025_campos`)

Com a vigência da Resolução CMN nº 4.966/2021 em março de 2025, rubricas como provisões de crédito e classificação de risco deixaram de ser diretamente comparáveis ao padrão anterior. Em vez de forçar a união semântica de conceitos distintos, a camada Gold expõe todos os campos publicados de 2025+ em `fato_ifdata_2025_campos` e oferece `view_resumo_prudencial_serie` especificamente para os agregados comparáveis (`Ativo Total` e `Patrimônio Líquido` de Conglomerados Prudenciais), com a coluna explícita `regime_contabil`.

## Inventário dos Modelos dbt (`src/bacen_ifdata/data_analytics/models/gold/`)

### Dimensões (13 tabelas + 1 intermediária)

- **Entidade e calendário:** `dim_instituicao`, `dim_tempo`, `dim_localizacao` e a intermediária `int_instituicao_enriquecida`.
- **Atributos cadastrais (via seeds):** `dim_segmento`, `dim_consolidado`, `dim_controle`, `dim_classe_instituicao`.
- **Dimensões de carteira de crédito (via seeds):** `dim_produto_credito`, `dim_faixa_vencimento`, `dim_atividade`, `dim_porte`, `dim_risco`, `dim_regiao`.

### Fatos (14 tabelas) e Views (5 views)

- **Fatos contábeis e prudenciais históricos (`2000–2024`):** `fato_resumo_financeiro`, `fato_balanco_patrimonial`, `fato_demonstracao_resultado`, `fato_capital_prudencial`.
- **Fatos de carteira de crédito (`2012–2024`):** `fato_carteira_credito_produto`, `fato_carteira_credito_atividade`, `fato_carteira_credito_porte`, `fato_carteira_credito_indexador`, `fato_carteira_credito_totais`, `fato_risco_credito`, `fato_regiao_credito`, `fato_operacoes_clientes`.
- **Fato cambial (`2014–2023`):** `fato_movimentacao_cambio` (valores em `US$ mil`).
- **Fato do leiaute atual (`2025+`):** `fato_ifdata_2025_campos`.
- **Views analíticas:** `view_resumo_financeiro_relatorios`, `view_balanco_patrimonial_relatorios`, `view_dre_relatorios`, `view_instituicoes_historico_nomes` e `view_resumo_prudencial_serie`.

## Como Estender o Projeto dbt

1. **Novos modelos Gold:** adicione o arquivo `.sql` em `src/bacen_ifdata/data_analytics/models/gold/`, documente colunas e testes em `schema.yml` e use CTEs (`WITH`) para isolar leitura da camada `silver` e regras de negócio.
2. **Novas colunas na Silver:** colunas adicionadas aos schemas Python aparecem automaticamente nas tabelas Silver após o carregamento; exponha-as no modelo Gold correspondente e adicione testes de reconciliação em `src/bacen_ifdata/data_analytics/tests/reconciliacao/`.
3. **Execução e validação:**

   ```bash
   cd src/bacen_ifdata/data_analytics
   uv run --env-file ../../../.env dbt deps
   uv run --env-file ../../../.env dbt build
   ```

## Justificativa Tecnológica

- **SQL declarativo com dbt:** concentra regras de negócio, linhagem e testes automatizados em arquivos versionados e legíveis por analistas financeiros e engenheiros de dados.
- **DuckDB in-process:** processamento colunar vetorizado capaz de construir todo o histórico trimestral desde 2000 em segundos na máquina local, sem infraestrutura distribuída.
- **Desacoplamento Silver/Gold:** permite evoluir ou reconstruir modelos analíticos e views sem refazer coleta Selenium ou parsing dos CSVs brutos.
