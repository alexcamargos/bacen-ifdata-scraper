# Dicionários de colunas do IF.data a partir de 2025

Os documentos seguem a organização `AAAA-MM/<escopo>/<relatório>.pdf`. O [manifesto](manifesto.json) registra os identificadores do catálogo, a URL oficial e o hash SHA-256 de cada arquivo.

```bash
uv run python ifdata.py --download-dictionaries
```

Use `--data-base`, `--institution` ou `--report` para baixar uma seleção específica. Para a Segmentação de março de 2025, o endpoint de PDF do portal retornou erro interno; por isso, o arquivo [JSON de Segmentação](2025-03/prudential_conglomerates/segmentation.json) reúne a definição do relatório e os metadados de suas colunas obtidos diretamente no portal (com ambas as URLs registradas no próprio arquivo).

Fonte oficial: [IF.data — Banco Central do Brasil](https://www3.bcb.gov.br/ifdata/).
