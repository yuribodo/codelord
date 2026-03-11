"""Query engine: local search, global search, and raw fallback."""

import json
import os
import re
import sqlite3
import struct
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Literal, Optional

from db_schema import open_db


# B6: Module-level model cache
_embedding_model = None


def _get_embedding_model():
    """Return cached embedding model, loading once on first call."""
    global _embedding_model
    if _embedding_model is None:
        from sentence_transformers import SentenceTransformer
        _embedding_model = SentenceTransformer("all-MiniLM-L6-v2")
    return _embedding_model


@dataclass
class SearchResult:
    mode: str = ""
    # Local search
    entities: List[dict] = field(default_factory=list)
    relationships: List[dict] = field(default_factory=list)
    community_summaries: List[dict] = field(default_factory=list)  # B3: list of {id, summary}
    community_summary: str = ""  # backwards compat — first summary
    chunks: List[dict] = field(default_factory=list)
    # Global search
    global_answer: str = ""
    themes: List[str] = field(default_factory=list)
    # B4: bridge data for global search
    bridge_prompts: List[dict] = field(default_factory=list)
    # Both
    source_notes: List[str] = field(default_factory=list)
    query_time_ms: int = 0


GLOBAL_SIGNALS = [
    "what patterns", "summarize", "overview", "main themes",
    "how do i approach", "what have i learned", "across projects",
    "overall", "typically", "usually", "what are my",
]

MAP_PROMPT = """Cluster knowledge summary:
{community_summary}

Developer's question: {query}

If this cluster's knowledge is relevant to the question, provide a partial answer (max 150 words).
Start your response with: SCORE: [0-100]
If not relevant at all, respond with only: SCORE: 0

Be direct. Only include information actually present in the cluster summary."""

REDUCE_PROMPT = """You are synthesizing partial answers into a final response for a developer.

Developer's question: {query}

Partial answers from different knowledge clusters (ordered by relevance):
{partial_answers}

Write a comprehensive response that:
1. Directly answers the question
2. Synthesizes insights from multiple clusters when they relate
3. Identifies overarching themes
4. Is honest about what the vault does/doesn't contain

Max 400 words. Be specific and actionable."""


def classify_query(query: str, db_path: str) -> str:
    """Classify a query as 'local' or 'global'."""
    query_lower = query.lower()

    for signal in GLOBAL_SIGNALS:
        if signal in query_lower:
            return "global"

    try:
        conn = sqlite3.connect(db_path)
        entities = conn.execute("SELECT name FROM nodes").fetchall()
        conn.close()

        for (name,) in entities:
            if name.lower() in query_lower:
                return "local"
    except Exception:
        pass

    return "local"


def search(
    query: str,
    vault_path: str,
    db_path: Optional[str] = None,
    mode: Literal["auto", "local", "global", "raw"] = "auto",
    llm_client=None,
) -> SearchResult:
    """
    Search the vault using GraphRAG.
    mode="auto": classify and route.
    mode="local": entity resolution + graph traversal.
    mode="global": community map-reduce (or bridge/fallback).
    mode="raw": grep fallback.
    """
    start = time.time()

    if db_path is None:
        db_path = str(Path(vault_path) / ".graphrag" / "index.db")

    if mode == "raw":
        return _raw_search(query, vault_path, start)

    if not Path(db_path).exists():
        if mode == "auto":
            return _raw_search(query, vault_path, start)
        return SearchResult(mode=mode, query_time_ms=_elapsed(start))

    if mode == "auto":
        mode = classify_query(query, db_path)

    if mode == "local":
        return _local_search(query, db_path, vault_path, start)
    elif mode == "global":
        return _global_search(query, db_path, vault_path, start, llm_client)

    return SearchResult(mode=mode, query_time_ms=_elapsed(start))


def _local_search(
    query: str, db_path: str, vault_path: str, start: float,
) -> SearchResult:
    """Local search: embed query -> KNN -> multi-cluster graph traversal -> context."""
    result = SearchResult(mode="local")

    try:
        model = _get_embedding_model()
        query_vec = model.encode(query)
        query_bytes = struct.pack(f"{len(query_vec)}f", *query_vec.tolist())

        conn = open_db(db_path)

        # KNN: get top 10 candidates (more than needed to skip orphans)
        rows = conn.execute(
            "SELECT entity_id, distance FROM entity_embeddings "
            "WHERE embedding MATCH ? ORDER BY distance LIMIT 10",
            (query_bytes,),
        ).fetchall()

        if not rows:
            conn.close()
            result.query_time_ms = _elapsed(start)
            return result

        # B1 + B2: collect up to 3 non-overlapping clusters, skipping orphans
        visited_global = set()
        clusters_found = 0
        best_orphan = None

        for entity_id, distance in rows:
            if entity_id in visited_global:
                continue

            entity = conn.execute(
                "SELECT id, name, type, description, degree, community_l1 "
                "FROM nodes WHERE id = ?",
                (entity_id,),
            ).fetchone()

            if not entity:
                continue

            degree = entity[4]

            # B1: skip orphan nodes, but remember the best one as fallback
            if degree == 0:
                if best_orphan is None:
                    best_orphan = entity
                continue

            # Traverse this cluster
            cluster_entities, cluster_rels = _traverse_cluster(conn, entity, visited_global)
            result.entities.extend(cluster_entities)
            result.relationships.extend(cluster_rels)

            # B3: community summary for this cluster's root entity
            community_id = entity[5]
            if community_id:
                comm = conn.execute(
                    "SELECT id, summary FROM communities WHERE id = ?",
                    (community_id,),
                ).fetchone()
                if comm and comm[1]:
                    result.community_summaries.append({"id": comm[0], "summary": comm[1]})

            clusters_found += 1
            if clusters_found >= 3:
                break

        # B1: if all candidates were orphans, use best orphan with its community
        if clusters_found == 0 and best_orphan:
            result.entities.append({
                "id": best_orphan[0], "name": best_orphan[1],
                "type": best_orphan[2], "description": best_orphan[3],
            })
            visited_global.add(best_orphan[0])
            community_id = best_orphan[5]
            if community_id:
                comm = conn.execute(
                    "SELECT id, summary FROM communities WHERE id = ?",
                    (community_id,),
                ).fetchone()
                if comm and comm[1]:
                    result.community_summaries.append({"id": comm[0], "summary": comm[1]})

        # Backwards compat: first community summary
        if result.community_summaries:
            result.community_summary = result.community_summaries[0]["summary"]

        # Collect source chunks for all found entities
        for ent in result.entities:
            chunks = conn.execute(
                "SELECT note_path, text FROM chunks WHERE entity_ids LIKE ?",
                (f'%{ent["id"]}%',),
            ).fetchall()
            for path, text in chunks:
                result.source_notes.append(path)
                result.chunks.append({"note_path": path, "text": text[:200]})

        result.source_notes = list(set(result.source_notes))
        conn.close()

    except Exception:
        return _raw_search(query, vault_path, start)

    result.query_time_ms = _elapsed(start)
    return result


def _traverse_cluster(conn, root_entity, visited_global: set):
    """Depth-2 traversal from a root entity. Updates visited_global in-place."""
    entities = []
    relationships = []

    root_id, root_name, root_type, root_desc = root_entity[0], root_entity[1], root_entity[2], root_entity[3]
    visited_global.add(root_id)
    entities.append({
        "id": root_id, "name": root_name,
        "type": root_type, "description": root_desc,
    })

    # Depth 1
    neighbors = _get_neighbors(conn, root_id)
    for n_id, n_name, n_type, n_desc, edge_desc in neighbors:
        if n_id not in visited_global:
            visited_global.add(n_id)
            entities.append({
                "id": n_id, "name": n_name,
                "type": n_type, "description": n_desc,
            })
            relationships.append({
                "source": root_name, "target": n_name,
                "description": edge_desc,
            })

            # Depth 2
            for n2_id, n2_name, n2_type, n2_desc, e2_desc in _get_neighbors(conn, n_id):
                if n2_id not in visited_global:
                    visited_global.add(n2_id)
                    entities.append({
                        "id": n2_id, "name": n2_name,
                        "type": n2_type, "description": n2_desc,
                    })
                    relationships.append({
                        "source": n_name, "target": n2_name,
                        "description": e2_desc,
                    })

    return entities, relationships


def _global_search(
    query: str, db_path: str, vault_path: str, start: float, llm_client=None,
) -> SearchResult:
    """Global search: community similarity -> MAP -> REDUCE (or bridge/fallback)."""
    result = SearchResult(mode="global")

    try:
        model = _get_embedding_model()
        query_vec = model.encode(query)
        query_bytes = struct.pack(f"{len(query_vec)}f", *query_vec.tolist())

        conn = open_db(db_path)

        rows = conn.execute(
            "SELECT community_id, distance FROM community_embeddings "
            "WHERE embedding MATCH ? ORDER BY distance LIMIT 20",
            (query_bytes,),
        ).fetchall()

        relevant = [(cid, dist) for cid, dist in rows if dist < 1.4]

        if not relevant:
            conn.close()
            result.query_time_ms = _elapsed(start)
            return result

        communities = []
        for cid, dist in relevant:
            row = conn.execute(
                "SELECT id, summary FROM communities WHERE id = ?", (cid,)
            ).fetchone()
            if row and row[1]:
                communities.append({"id": row[0], "summary": row[1], "distance": dist})

        # Collect source notes for all relevant communities
        for comm in communities:
            _collect_community_sources(conn, comm["id"], result)

        conn.close()

        if not communities:
            result.query_time_ms = _elapsed(start)
            return result

        # B4: If llm_client provided, do full MAP/REDUCE
        if llm_client is not None:
            return _global_search_with_llm(
                query, communities, result, llm_client, start
            )

        # B4: If no llm_client, try bridge mode — return prompts for caller
        # Check if anthropic is available and ANTHROPIC_API_KEY is set
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if api_key:
            try:
                import anthropic
                llm_client = anthropic.Anthropic()
                return _global_search_with_llm(
                    query, communities, result, llm_client, start
                )
            except Exception:
                pass

        # B5: No LLM available — return community summaries directly
        return _global_search_fallback(query, communities, result, start)

    except Exception as e:
        result.global_answer = f"Error during global search: {e}"

    result.query_time_ms = _elapsed(start)
    return result


def _global_search_with_llm(query, communities, result, llm_client, start):
    """Full MAP/REDUCE global search with LLM."""
    def map_community(comm):
        prompt = MAP_PROMPT.format(
            community_summary=comm["summary"], query=query
        )
        try:
            resp = llm_client.messages.create(
                model="claude-haiku-4-5-20251001",
                max_tokens=300,
                messages=[{"role": "user", "content": prompt}],
            )
            text = resp.content[0].text
            score_match = re.search(r"SCORE:\s*(\d+)", text)
            score = int(score_match.group(1)) if score_match else 0
            answer = re.sub(r"SCORE:\s*\d+\s*", "", text).strip()
            return {"score": score, "answer": answer, "community_id": comm["id"]}
        except Exception:
            return {"score": 0, "answer": "", "community_id": comm["id"]}

    with ThreadPoolExecutor(max_workers=5) as executor:
        partial_results = list(executor.map(map_community, communities))

    partial_results = [r for r in partial_results if r["score"] > 0]
    partial_results.sort(key=lambda x: x["score"], reverse=True)

    if not partial_results:
        result.query_time_ms = _elapsed(start)
        return result

    partial_text = "\n\n".join(
        f"[Score: {r['score']}] {r['answer']}" for r in partial_results
    )

    reduce_prompt = REDUCE_PROMPT.format(
        query=query, partial_answers=partial_text
    )

    resp = llm_client.messages.create(
        model="claude-sonnet-4-6-20250514",
        max_tokens=800,
        messages=[{"role": "user", "content": reduce_prompt}],
    )
    result.global_answer = resp.content[0].text
    result.themes = [r["community_id"] for r in partial_results[:5]]

    result.source_notes = list(set(result.source_notes))
    result.query_time_ms = _elapsed(start)
    return result


def _global_search_fallback(query, communities, result, start):
    """B5: Non-LLM fallback — return top community summaries ranked by similarity."""
    top = communities[:5]

    summaries = []
    for comm in top:
        summaries.append(f"**{comm['id']}**: {comm['summary']}")

    result.global_answer = (
        "No LLM available for synthesis. Top community summaries by relevance:\n\n"
        + "\n\n".join(summaries)
    )
    result.themes = [c["id"] for c in top]
    result.source_notes = list(set(result.source_notes))
    result.query_time_ms = _elapsed(start)
    return result


def _collect_community_sources(conn, community_id, result):
    """Collect source notes from nodes belonging to a community."""
    if community_id.startswith("L0"):
        col = "community_l0"
    elif community_id.startswith("L2"):
        col = "community_l2"
    else:
        col = "community_l1"

    nodes = conn.execute(
        f"SELECT source_notes FROM nodes WHERE {col} = ?",
        (community_id,),
    ).fetchall()
    for (sn,) in nodes:
        if sn:
            try:
                for note in json.loads(sn):
                    result.source_notes.append(note)
            except Exception:
                pass


def _raw_search(query: str, vault_path: str, start: float) -> SearchResult:
    """Grep-based fallback search."""
    result = SearchResult(mode="raw")
    vault = Path(vault_path)

    if not vault.exists():
        result.query_time_ms = _elapsed(start)
        return result

    terms = query.lower().split()

    for md_file in vault.rglob("*.md"):
        try:
            text = md_file.read_text(encoding="utf-8")
            text_lower = text.lower()
            if any(term in text_lower for term in terms):
                rel_path = str(md_file.relative_to(vault)).replace("\\", "/")
                result.source_notes.append(rel_path)
                result.chunks.append({
                    "note_path": rel_path,
                    "text": text[:300],
                })
        except Exception:
            continue

    result.query_time_ms = _elapsed(start)
    return result


def _get_neighbors(conn, node_id: str):
    """Get immediate neighbors of a node via edges."""
    neighbors = []

    rows = conn.execute(
        "SELECT n.id, n.name, n.type, n.description, e.description "
        "FROM edges e JOIN nodes n ON e.target_id = n.id "
        "WHERE e.source_id = ?",
        (node_id,),
    ).fetchall()
    neighbors.extend(rows)

    rows = conn.execute(
        "SELECT n.id, n.name, n.type, n.description, e.description "
        "FROM edges e JOIN nodes n ON e.source_id = n.id "
        "WHERE e.target_id = ?",
        (node_id,),
    ).fetchall()
    neighbors.extend(rows)

    return neighbors


def _elapsed(start: float) -> int:
    return int((time.time() - start) * 1000)
