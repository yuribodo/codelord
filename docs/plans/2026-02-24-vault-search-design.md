# Vault Search — Design Document

**Date:** 2026-02-24
**Status:** Approved

## Problem

O codelord só carrega notas que estão explicitamente linkadas no project map. Se uma nota existe no vault mas não foi linkada, ela é invisível durante a sessão — mesmo que seja diretamente relevante para o que o usuário está trabalhando.

Não há lógica de raciocínio ou busca: nenhum mecanismo para encontrar conhecimento relevante baseado no que o usuário está descrevendo.

## Solução

Novo skill `/codelord:search` com routing automático via CLAUDE.md e session-start.sh.

Inspirado no arscontexta, que usa 3 camadas (ripgrep → embeddings → LLM reranking). Codelord implementa versão adaptada: multi-dimensional grep + LLM reranking inline + fallback opcional para qmd se disponível.

## Arquitetura

### Componentes

1. **`skills/search/SKILL.md`** — novo skill
2. **`CLAUDE.md`** — nova regra de routing na tabela
3. **`hooks/session-start.sh`** — nova regra de routing no bloco EXTREMELY_IMPORTANT

### Fluxo do skill

```
$ARGUMENTS = descrição da task/problema do usuário

Step 1: Vault path + REPO_ROOT
Step 2: Classificação de intent (implementation/design/debug/learning)
Step 3: Extração de keywords (3-5 termos do $ARGUMENTS)
Step 4: Busca multi-dimensional
  4a. Filename/título
  4b. Frontmatter (topics, technology)
  4c. Body content
Step 5: LLM reranking — avalia conexão genuína vs overlap superficial
Step 6: Apresenta resultados ranqueados
Step 7: Carrega confirmados no contexto
```

### Classificação de intent → tipo de nota

| Intent | Tipos de nota alvo | Campos de busca prioritários |
|--------|-------------------|------------------------------|
| Implementando feature | `pattern`, `how-to` | technology, topics |
| Decisão de design | `decision`, `trade-off` | topics |
| Debugando problema | `learning`, `anti-pattern` | technology, body |
| Aprendendo conceito | `reference` | title, topics, body |

### Busca multi-dimensional

```bash
# Camada 1: título (peso alto)
ls vault/notes/ | grep -i "KEYWORD"

# Camada 2: frontmatter (peso alto)
grep -rl "topics:.*KEYWORD\|technology:.*KEYWORD" vault/notes/

# Camada 3: body (peso médio)
grep -ril "KEYWORD" vault/notes/
```

Merge deduplica resultados. Camada 1+2 têm prioridade no reranking.

### LLM reranking inline

Para cada candidato, Claude lê a nota e classifica:
- **Direta** — carrega automaticamente
- **Relacionada** — apresenta ao usuário para confirmar
- **Superficial** — descarta silenciosamente

Esse passo é gratuito: Claude já está lendo os arquivos, só precisa ser instruído a avaliar relevância genuína.

### Fallback para qmd (opcional)

```
if mcp__qmd__vector_search available:
  → usar semantic search como camada 2b
  → LLM reranking sobre resultados combinados
else:
  → grep multi-dimensional + LLM reranking
```

### Output do skill

```
--=={ codelord:search }==--

  Query: "autenticação JWT stateless"
  Intent: implementation
  Keywords: jwt, auth, token, stateless

  Found 3 relevant notes:

  [direct]
  1. [[jwt-tokens-are-stateless-by-design]]
     "Directly relevant — addresses stateless auth design"

  [related]
  2. [[validate-at-system-boundaries]]
     "Applicable validation pattern for login route"

  Load direct automatically. Load related? (yes / no / 1 2)
```

### Routing automático

**CLAUDE.md** — adicionar à tabela de routing:
```
| Usuário descreve task, problema ou dúvida técnica | /codelord:search [descrição] |
```

**session-start.sh** — adicionar ao bloco EXTREMELY_IMPORTANT:
```
- When the user describes a task, problem, or technical question:
  invoke /codelord:search passing their description as argument
```

## O que NÃO entra (YAGNI)

- Sem índice persistente — busca ao vivo no filesystem
- Sem embeddings próprios — qmd só se já disponível como MCP
- Sem busca em session logs — apenas vault/notes/
- Sem score numérico complexo — camadas de prioridade + LLM reranking são suficientes

## Arquivos modificados

| Arquivo | Mudança |
|---------|---------|
| `skills/search/SKILL.md` | Criar |
| `CLAUDE.md` | Adicionar linha na tabela de routing |
| `hooks/session-start.sh` | Adicionar regra no bloco EXTREMELY_IMPORTANT |
