---
description: Fix four interrelated bugs in GraphRAG incremental reindexing that silently lose entities, edges, and provenance
created: 2026-03-09
status: done
---

# Spec: GraphRAG Incremental Reindex Fixes

## Purpose

Incremental reindexing can silently lose entities, overwrite provenance, miss chunks in search, and leave stale edges. These four bugs compound — fixing any one alone still leaves data loss paths open.

## Behaviour

### P1: Reuse cached extractions for unchanged chunks

When a note is reindexed, `extract_from_chunk` returns empty for unchanged chunks. Stage 3 must reload stored `extraction_json` for those chunks so their entities/relationships flow into `build_graph`.

**Before:** unchanged chunks contribute nothing → purge deletes their entities.
**After:** unchanged chunks contribute their cached entities → purge only deletes truly removed entities.

### P2: Merge node provenance on update

`INSERT OR REPLACE` on nodes must merge `source_notes` and `description` with existing data instead of overwriting.

**Before:** reindexing note A overwrites node's `source_notes` to `["A"]`, losing `["A", "B"]`.
**After:** existing sources are merged — node keeps `["A", "B"]`.

### P3: Use canonical IDs for chunk-entity joins

After dedup, update chunks' `entity_ids` to store canonical node IDs. Local search uses entity ID instead of name for LIKE lookup.

**Before:** canonical name differs from raw name → LIKE misses chunks.
**After:** chunks store canonical IDs → LIKE always matches.

### P4: Clean stale edges on reindex

Add `source_note` column to edges. Populate on insert. During purge, delete non-wiki-link edges belonging to reindexed notes before re-inserting.

**Before:** old edges with different descriptions persist forever.
**After:** edges from reindexed notes are cleared and re-created cleanly.

## Mapping

| Behaviour | File | Lines |
|-----------|------|-------|
| P1 | pipeline.py | stage 3 extract loop |
| P2 | graph_builder.py | node INSERT OR REPLACE block |
| P3 | graph_builder.py + query.py | post-dedup + _local_search |
| P4 | db_schema.py + graph_builder.py | edges schema + purge + edge insert |
