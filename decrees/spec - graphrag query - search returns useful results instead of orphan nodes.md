---
description: Fix GraphRAG query engine so local search traverses past orphan nodes and global search works without external API key
created: 2026-03-10
status: active
---

# spec: graphrag query reliability

## Purpose

The GraphRAG index is built correctly (471 nodes, 797 edges, 305 communities with summaries), but the query engine returns near-empty results. Three root causes:

1. Local search hits orphan nodes (degree=0) and stops — no fallback to the next KNN candidate
2. Graph concentration — `vault-pipeline` holds 20% of all edges, so many queries land on it or on disconnected satellites
3. Global search calls `anthropic.Anthropic()` directly — requires an API key that doesn't exist in the Claude Code runtime context

The result: `/vault [query]` is effectively broken for both search modes.

## Behaviour

### B1: Local search skips orphan nodes

When the top KNN entity has degree=0, the search must try the next candidates (up to 5) until it finds one with at least 1 edge. If all 5 are orphans, return the best orphan with its community summary instead of an empty result.

**Before:** query returns 1 entity, 0 relationships, 0-1 source notes.
**After:** query returns the first connected entity with its full depth-2 subgraph.

### B2: Local search returns multiple entity clusters

Instead of only using the single top match, collect the top 3 non-overlapping entity clusters (each from a different KNN hit). Merge their entities, relationships, and source notes. Deduplicate by entity ID.

**Before:** 1 entity cluster, often incomplete.
**After:** up to 3 clusters, giving broader coverage of the query topic.

### B3: Local search includes community context for all returned entities

For each entity cluster, include the community summary of the top entity's community. This provides topic-level context even when the direct graph traversal is sparse.

**Before:** community summary only if the single top entity had one.
**After:** up to 3 community summaries, one per cluster.

### B4: Global search works without API key (bridge mode)

Global search currently imports `anthropic` and calls the API directly. This fails in Claude Code context where no API key is available.

Replace the direct API call with a bridge approach: the query function returns the MAP prompts as structured data, and the caller (the `/vault` skill) processes them using Claude Code's own LLM capability, then passes responses back.

**Before:** global search crashes with missing API key or returns error.
**After:** global search works seamlessly when called from `/vault [query]` via bridge.

### B5: Global search fallback when bridge is unavailable

When global search is called outside Claude Code (no bridge, no API key), fall back to a non-LLM summary: return the top 5 community summaries ranked by embedding similarity, with their source notes. No MAP/REDUCE — just direct community retrieval.

**Before:** crashes or returns empty.
**After:** returns relevant community summaries without LLM synthesis.

### B6: Query performance — cache embedding model

The embedding model (`all-MiniLM-L6-v2`) is loaded fresh on every query (~8s). Cache the model instance across queries within the same process invocation.

**Before:** every query pays 8s model load overhead.
**After:** first query loads the model, subsequent queries reuse it.

## Mapping

- `generators/graphrag/query.py` — B1: `_local_search` skips degree=0 nodes, tries next KNN candidate
- `generators/graphrag/query.py` — B2: `_local_search` collects up to 3 clusters via `_traverse_cluster`
- `generators/graphrag/query.py` — B3: `community_summaries` list populated per cluster, `community_summary` backwards compat
- `generators/graphrag/query.py` — B4: `_global_search` checks for `llm_client` / API key, falls through to B5
- `generators/graphrag/query.py` — B5: `_global_search_fallback` returns top 5 community summaries without LLM
- `generators/graphrag/query.py` — B6: `_get_embedding_model` caches at module level, 2nd query ~18ms vs ~8s
