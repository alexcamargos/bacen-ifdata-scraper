# Política de Segurança

Esta política cobre o pacote `bacen-ifdata-scraper`, a interface de linha de
comando (`ifdata.py`), o pipeline de coleta e processamento dos relatórios do
IF.data e o processo de publicação no PyPI.

## Versões Suportadas

| Versão | Suporte de segurança |
| :--- | :---: |
| `0.1.x` (branch `main`) | Sim |
| `< 0.1.0` | Não |

## Como relatar uma vulnerabilidade

Envie o relato em particular ao mantenedor com o assunto
`[Segurança] bacen-ifdata-scraper`. Mantenha os detalhes da vulnerabilidade fora
de issues, pull requests e outros canais públicos.
[alexcamargos@gmail.com](mailto:alexcamargos@gmail.com)

### Informações para a triagem

- Componente afetado, versão instalada ou hash do commit e ambiente em que o
  problema apareceu.
- Comportamento observado, condições em que ocorreu e impacto para usuários
  ou para a integridade dos dados.
- Se o problema envolver um relatório do IF.data, indique a data-base, o
  relatório e o escopo institucional. Se envolver uma dependência, informe o
  nome, a versão e o identificador do aviso de segurança, se houver.

Antes de enviar logs ou anexos, remova tokens, senhas, dados pessoais e outros
segredos. Se houver um prazo de divulgação previsto, informe-o no primeiro
contato.

## Triagem e divulgação

O mantenedor avalia o impacto e identifica as versões afetadas. Se precisar de
mais informações, responde pelo mesmo canal. Combine com o mantenedor a data e
o conteúdo de qualquer divulgação pública para dar tempo de preparar uma
correção ou orientar os usuários sobre como reduzir o risco.

Os avisos públicos do projeto ficam disponíveis no
[GitHub Security Advisories](https://github.com/alexcamargos/bacen-ifdata-scraper/security/advisories).
