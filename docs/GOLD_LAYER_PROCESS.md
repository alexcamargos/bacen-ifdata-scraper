# Processo de Geração da Camada Gold (ETL e Modelagem)

Este documento detalha o fluxo técnico executado pelo projeto dbt (`src/bacen_ifdata/data_analytics`) para construir as dimensões, tabelas fato, views e validações de reconciliação da Camada Gold a partir da Camada Silver.

## Visão Geral do Fluxo de Dados

A construção segue a ordem lógica **Seeds e Dimensões → Modelos Intermediários → Fatos → Views Analíticas → Testes de Qualidade e Reconciliação**, preservando integridade referencial em todo o Star Schema.

```mermaid
flowchart TD
    subgraph SilverLayer["Camada Silver (read_only attach)"]
        S_PRUD["Fontes Prudenciais (2000–2024)"]
        S_FIN["Fontes Financeiras (2000–2024)"]
        S_IND["Fontes Individuais (2000–2024)"]
        S_SCR["Fontes SCR (2012–2014)"]
        S_EXCH["Fontes Câmbio (2014–2023)"]
        S_2025["ifdata_2025_campos (2025+)"]
    end

    subgraph Dimensions["Dimensões e Seeds"]
        SEEDS[("10 Seeds de Domínio")]
        DIM_INST[["dim_instituicao"]]
        DIM_TEMPO[["dim_tempo"]]
        INT_INST[["int_instituicao_enriquecida"]]
    end

    subgraph Facts["Tabelas Fato"]
        F_RES["fato_resumo_financeiro"]
        F_BAL["fato_balanco_patrimonial"]
        F_DRE["fato_demonstracao_resultado"]
        F_CAP["fato_capital_prudencial"]
        F_CRED["fato_carteira_credito_* / risco / regiao / clientes"]
        F_CAM["fato_movimentacao_cambio"]
        F_2025["fato_ifdata_2025_campos"]
    end

    subgraph Views["Views Analíticas"]
        V_HIST["view_*_relatorios + historico_nomes"]
        V_SERIE["view_resumo_prudencial_serie"]
    end

    S_PRUD & S_FIN & S_IND & S_SCR & S_EXCH -->|"UNION + QUALIFY"| DIM_INST
    S_PRUD & S_FIN & S_IND & S_SCR & S_EXCH & S_2025 -->|"Datas distintas"| DIM_TEMPO
    SEEDS --> DIM_INST --> INT_INST

    S_PRUD & S_FIN & S_IND --> F_RES & F_BAL & F_DRE
    S_PRUD & S_FIN --> F_CAP
    S_FIN & S_SCR -->|"Unpivot e normalização"| F_CRED
    S_EXCH --> F_CAM
    S_2025 --> F_2025

    F_RES & F_BAL & F_DRE & INT_INST --> V_HIST
    F_RES & F_2025 --> V_SERIE
```

## 1. Geração das Dimensões

### `dim_instituicao`: Unificação dos Escopos Institucionais

A tabela `dim_instituicao` consolida todas as instituições presentes na camada Silver histórica (`2000–2024`):

- **Fontes unificadas (`UNION`):**
  1. **Conglomerado Prudencial:** resumo, ativo, passivo, DRE, capital e segmentação.
  2. **Conglomerado Financeiro:** resumo, ativo, passivo, DRE, capital e relatórios de carteira de crédito padrão.
  3. **Conglomerado Financeiro (SCR):** relatórios de carteira de crédito SCR (`2012-06`..`2014-03`) e fallback para instituições presentes apenas em relatórios de crédito.
  4. **Instituicao Individual:** resumo, ativo, passivo e DRE (mantendo a grafia sem cedilha/acento na coluna `tipo_instituicao`).
  5. **Instituição de Câmbio:** movimentação trimestral de câmbio.
- **Chave surrogada composta:** `generate_instituicao_id('codigo_origem', 'tipo_instituicao')` calcula `md5(cast(cast(codigo_origem as bigint) as varchar) || tipo_instituicao)`, garantindo unicidade por escopo.
- **Deduplicação (SCD Tipo 1):** `QUALIFY row_number() OVER (PARTITION BY id_instituicao ORDER BY data_base DESC, ...)` seleciona o registro mais recente com atributos cadastrais preenchidos (`id_consolidado`, `id_segmento`, `id_controle`).
- **Normalização de chaves de domínio:** `segmento`, `consolidado_bancario`, `tipo_de_controle`, `tipo_de_instituicao` e localização (`cidade`, `uf`, `regiao`) são convertidos em hashes MD5 determinísticos (`lower()` onde aplicável) para ligação com as dimensões derivadas dos seeds.

### `dim_tempo`: Calendário Mestre

Coleta todas as `data_base` distintas das tabelas Silver históricas e de `ifdata_2025_campos`, gerando `id_data` (`YYYYMMDD` via macro `format_date_id`), `data` (`DATE`), `ano`, `trimestre` e `mes`.

### `int_instituicao_enriquecida`

Modelo intermediário que pré-resolve os joins entre `dim_instituicao`, `dim_segmento`, `dim_localizacao`, `dim_controle`, `dim_consolidado` e `dim_classe_instituicao`, reutilizado pelas quatro views históricas de relatórios.

## 2. Geração dos Fatos Contábeis e Prudenciais (`2000–2024`)

### `fato_resumo_financeiro`

Consolida `*_summary` de Conglomerados Prudenciais, Conglomerados Financeiros e Instituições Individuais, preservando `nome_instituicao_historico` e calculando `roe` e `roa` sobre o `lucro_liquido` da própria data-base (sem anualização).

### `fato_balanco_patrimonial`

Unifica Ativo (`*_assets`) e Passivo (`*_liabilities`) via `FULL OUTER JOIN` em `id_instituicao` e `id_data`:

```mermaid
flowchart LR
    Assets["Silver: *_assets"] --> Join["FULL OUTER JOIN (id_instituicao, id_data)"]
    Liabilities["Silver: *_liabilities"] --> Join
    Join --> Gold["Gold: fato_balanco_patrimonial"]
```

### `fato_demonstracao_resultado` e `fato_capital_prudencial`

- `fato_demonstracao_resultado`: unifica `*_income_statement` (Prudencial, Financeiro e Individual), preservando a convenção COSIF de acumulação semestral (3 meses em março/setembro e 6 meses em junho/dezembro).
- `fato_capital_prudencial`: unifica `financial_conglomerates_capital_information` (`2000-12`..`2014-12`) e `prudential_conglomerates_capital_information` (`2015-03`..`2024-12`).

## 3. Geração dos Fatos de Crédito e Câmbio

### Unificação SCR + Padrão e Normalização de Colunas

Os relatórios históricos de carteira de crédito abrangem `Conglomerado Financeiro (SCR)` (`2012-06`..`2014-03`) e `Conglomerado Financeiro` (`2014-06`..`2024-12`). A macro `historic_scr_product_column` harmoniza variações de nomenclatura de colunas de vencimento do período SCR antes da consolidação.

### Transformação via UNPIVOT (Formato Largo → Formato Longo)

Relatórios de carteira entregues na Silver com dezenas de colunas combinando modalidade/setor/porte e faixa de vencimento são despivotados e ligados às respectivas dimensões (`dim_produto_credito`, `dim_faixa_vencimento`, `dim_atividade`, `dim_porte`, `dim_risco`, `dim_regiao`):

- `fato_carteira_credito_produto`
- `fato_carteira_credito_atividade`
- `fato_carteira_credito_porte`
- `fato_risco_credito`
- `fato_regiao_credito`

Os totais de conferência e parcelas não individualizadas/no exterior permanecem em `fato_carteira_credito_totais`, enquanto indexadores e contagens de clientes/operações ficam em `fato_carteira_credito_indexador` e `fato_operacoes_clientes`.

### Movimentação de Câmbio

`fato_movimentacao_cambio` carrega `foreign_exchange_quarterly_foreign_currency_flow` (`2014-12`..`2023-06`) preservando os valores publicados em milhares de dólares americanos (`US$ mil`).

## 4. Integração do Leiaute Atual (`2025+` — Resolução CMN nº 4.966/2021)

A partir de março de 2025, os relatórios do portal IF.data são publicados no catálogo `rest/relatorios2025a2030`:

- **`fato_ifdata_2025_campos`:** espelha a tabela Silver `ifdata_2025_campos` em formato longo (`escopo`, `relatorio`, `data_base`, `linha`, `ordem_coluna`, `codigo`, `instituicao`, `campo_original`, `eh_dimensao`, `valor_original`, `valor_numerico`, `formato_valor`, `arquivo_origem`) e adiciona `id_data` para integração com `dim_tempo`.
- **`view_resumo_prudencial_serie`:** concilia `Ativo Total` e `Patrimônio Líquido` de `Conglomerado Prudencial` entre `fato_resumo_financeiro` (`regime_contabil = 'cosif_ate_2024'`) e `fato_ifdata_2025_campos` (`regime_contabil = 'cosif_desde_2025'`) na unidade comum `BRL mil`.

## 5. Garantia de Qualidade e Reconciliação Contábil

O `dbt build` executa testes genéricos definidos em `schema.yml` (`unique`, `not_null`, `relationships`) e 9 testes singulares de reconciliação em `src/bacen_ifdata/data_analytics/tests/reconciliacao/`:

| Teste de reconciliação | O que valida |
| :--- | :--- |
| `test_reconciliacao_fatos_resumo_financeiro.sql` | Consistência entre Silver e `fato_resumo_financeiro` |
| `test_resumo_financeiro_grao.sql` | Unicidade do grão (`id_instituicao`, `id_data`) no resumo |
| `test_reconciliacao_fatos_bp_ativos.sql` | Reconciliação das rubricas de Ativo entre Silver e `fato_balanco_patrimonial` |
| `test_reconciliacao_fatos_bp_passivos.sql` | Reconciliação das rubricas de Passivo entre Silver e `fato_balanco_patrimonial` |
| `test_reconciliacao_fatos_dre.sql` | Reconciliação das rubricas de DRE entre Silver e `fato_demonstracao_resultado` |
| `test_carteira_credito_produto_silver.sql` | Reconciliação da carteira despivotada em `fato_carteira_credito_produto` com a Silver |
| `test_ifdata_2025_grao.sql` | Unicidade do grão `(escopo, relatorio, data_base, linha, ordem_coluna)` e corte `>= 2025-01-01` |
| `test_resumo_prudencial_serie_grao.sql` | Unicidade por `(codigo, data_base)` na série conciliada |
| `test_resumo_prudencial_serie_valores.sql` | Fidelidade de `ativo_total` e `patrimonio_liquido` frente às tabelas de origem |

## 6. Documentação Relacionada

- [Catálogo de Dados Gold](DATA_CATALOG.md): inventário completo de views, fatos, dimensões e seeds.
- [Regras de Domínio](DOMAIN_RULES.md): anti-dupla contagem, convenção semestral da DRE, unidades e limitações.
- [Cookbook de Consultas](COOKBOOK.md) e [Manifesto Semântico Gold](ai/gold_semantic_model.yaml).
