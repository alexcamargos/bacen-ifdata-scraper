# Como contribuir

O Bacen IF.data AutoScraper & Data Manager coleta os relatórios públicos do Banco Central do Brasil e os prepara para consulta analítica em DuckDB. Você pode contribuir com correções na coleta e no tratamento dos dados, melhorias nos modelos dbt, novos testes ou aprimoramentos na documentação.

Todas as pessoas que participam deste projeto comprometem-se a seguir o [Código de Conduta](CODE_OF_CONDUCT.md).

## Relatar um problema ou propor uma mudança

Busque um relato semelhante antes de abrir uma issue. Para relatar um erro,
inclua o comando executado, a versão do projeto e do Python, o resultado esperado
e o que ocorreu. Se o problema envolver dados, informe a data-base (`AAAA-MM`),
o relatório e o escopo institucional. Inclua a referência oficial do IF.data
quando ela ajudar a reproduzir o problema. [Issues do projeto](https://github.com/alexcamargos/bacen-ifdata-scraper/issues).

## Preparar o ambiente

Use Python 3.11 ou superior, Git e `uv`. Clone o repositório ou seu fork,
entre na raiz do projeto e crie uma branch a partir da `main`.

```bash
git switch -c fix/normalizacao-resumo
uv sync --locked
uv run --locked pre-commit install
```

Instale o hook em cada clone. Antes de um `git push`, o hook `pre-push` executa
o Ruff e a suíte do pytest. Se uma das verificações falhar, o Git cancela o envio.

Para testar a coleta no portal, use Firefox (com Selenium Manager automático ou GeckoDriver no `PATH`; se necessário, defina `IFDATA_FIREFOX_BINARY`).
Para executar o dbt diretamente, copie `.env.example` para `.env` e configure
`SILVER_DB_PATH` com o banco Silver de entrada e `GOLD_DB_PATH` com um caminho
local para o banco Gold de teste. Consulte o [Guia de Uso](docs/USAGE.md).

## Trabalhar no código e nos dados

- Mantenha o código reutilizável em `src/bacen_ifdata/`, os testes em `tests/`
  e os modelos dbt em `src/bacen_ifdata/data_analytics/`.
- Em Python, siga a PEP 8 e use anotações de tipo e docstrings no estilo Google
  para módulos, classes, funções e métodos. Inclua `Args`, `Returns` e `Raises`
  quando se aplicarem. Capture exceções específicas e registre a falha ou
  propague-a com contexto. As configurações de formatação e lint ficam no
  `pyproject.toml`.
- Ao criar módulos de contrato, mantenha-os autocontidos e use a biblioteca
  padrão. Cada implementação pode importar os contratos que consome. Faça a
  ligação entre implementações no ponto de composição, por injeção de
  dependência. Ao introduzir essa separação, inclua a verificação estática dos
  imports no CI. [Arquitetura do projeto](docs/ARCHITECTURE.md).
- Preserve os arquivos de `data/raw/`, os hashes SHA-256 e os metadados de
  origem. Registre republicações como novas versões e mantenha o fluxo de
  `data/raw/` para `data/interim/` e depois para `data/processed/`.
  [Pipeline de dados](docs/DATA_PIPELINE.md).
- Use relatórios e dicionários oficiais do Banco Central como referência.
  Ao alterar um campo ou indicador, confira o leiaute, a unidade publicada e
  o escopo institucional. Quando a mudança afetar os dois leiautes, valide
  ao menos uma data-base até 2024 e outra a partir de 2025.
  [Regras de domínio](docs/DOMAIN_RULES.md),
  [Dicionários do leiaute atual](docs/dicionario_dados/2025_em_diante/README.md).

Deixe arquivos temporários em `scratch/`. Mantenha `.env`, credenciais, arquivos
de `data/` e caches gerados fora dos commits.

## Validar a mudança

Execute as verificações estáticas e a suíte de testes a partir da raiz do projeto:

```bash
uv run ruff check .
uv run mypy src/
uv run pytest
```

Para verificar apenas a parte alterada, passe o caminho do teste. Por exemplo, para mudanças na coleta, execute `uv run pytest tests/scraper`. Alguns testes em `tests/integration/` precisam de CSVs oficiais ou de bancos DuckDB locais e são pulados quando os arquivos exigidos estão ausentes.

Escreva os testes como funções do pytest e use `mocker`, do `pytest-mock`,
quando precisar de mocks. Reserve dados sintéticos para fixtures de testes.

Para mudanças nos modelos dbt, configure o `.env`, prepare a base Silver com
dados oficiais e execute os comandos abaixo a partir da raiz do repositório.

```bash
cd src/bacen_ifdata/data_analytics
uv run --env-file ../../../.env dbt deps
uv run --env-file ../../../.env dbt build
```

Se a mudança afetar tabelas, colunas, unidades ou regras de cálculo expostas pela camada Gold, atualize a documentação correspondente ([Catálogo de Dados](docs/DATA_CATALOG.md), [Regras de Domínio](docs/DOMAIN_RULES.md), [Manifesto Semântico](docs/ai/gold_semantic_model.yaml) e [Changelog](CHANGELOG.md)).

## Enviar o pull request

Faça commits pequenos e coesos. Use o formato `<tipo>(<escopo>): <descrição>`,
com a descrição no imperativo e em português do Brasil. Os tipos usados são
`feat`, `fix`, `test`, `docs`, `chore`, `refactor`, `perf`, `ci` e `data`.

```text
fix(scraper): preservar a data-base no manifesto
test(transformer): cobrir campos ausentes no resumo prudencial
```

Abra o pull request para a `main` e descreva o problema, a mudança e os testes
executados. Vincule a issue, se houver. Para mudanças no pipeline, informe os
relatórios e as datas-base usados na validação e indique os testes que ficaram
pendentes por falta de dados locais.
