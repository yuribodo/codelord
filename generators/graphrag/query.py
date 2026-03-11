"""Query engine: local search, global search, and raw fallback."""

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


@dataclass
class SearchResult:
    mode: str = ""
    # Local search
    entities: List[dict] = field(default_factory=list)
    relationships: List[dict] = field(default_factory=list)
    community_summary: str = ""
    chunks: List[dict] = field(default_factory=list)
    # Global search
    global_answer: str = ""
    themes: List[str] = field(default_factory=list)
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

    # Check for global signals
    for signal in GLOBAL_SIGNALS:
        if signal in query_lower:
            return "global"

    # Check for entity name match
    try:
        conn = sqlite3.connect(db_path)
        entities = conn.execute("SELECT name FROM nodes").fetchall()
        conn.close()

        for (name,) in entities:
            if name.lower() in query_lower:
                return "local"
    except Exception:
        pass

    # Default: try embedding similarity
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
    mode="global": community map-reduce.
    mode="raw": grep fallback.
    """
    start = time.time()

    if db_path is None:
        db_path = str(Path(vault_path) / ".graphrag" / "index.db")

    # Raw mode: always works without index
    if mode == "raw":
        return _raw_search(query, vault_path, start)

    # Check index exists
    if not Path(db_path).exists():
        if mode == "auto":
            return _raw_search(query, vault_path, start)
        return SearchResult(mode=mode, query_time_ms=_elapsed(start))

    # Auto-classify
    if mode == "auto":
        mode = classify_query(query, db_path)

    if mode == "local":
        return _local_search(query, db_path, vault_path, start, llm_client)
    elif mode == "global":
        return _global_search(query, db_path, vault_path, start, llm_client)

    return SearchResult(mode=mode, query_time_ms=_elapsed(start))


def _local_search(
    query: str, db_path: str, vault_path: str, start: float, llm_client=None,
) -> SearchResult:
    """Local search: embed query -> KNN -> graph traversal -> context."""
    result = SearchResult(mode="local")

    try:
        from sentence_transformers import SentenceTransformer

        model = SentenceTransformer("all-MiniLM-L6-v2")
        query_vec = model.encode(query)
        query_bytes = struct.pack(f"{len(query_vec)}f", *query_vec.tolist())

        conn = open_db(db_path)

        # Find nearest entities
        rows = conn.execute(
            "SELECT entity_id, distance FROM entity_embeddings "
            "WHERE embedding MATCH ? ORDER BY distance LIMIT 5",
            (query_bytes,),
        ).fetchall()

        if not rows:
            conn.close()
            result.query_time_ms = _elapsed(start)
            return result

        top_entity_id = rows[0][0]

        # Get entity details
        entity = conn.execute(
            "SELECT id, name, type, description, community_l1 FROM nodes WHERE id = ?",
            (top_entity_id,),
        ).fetchone()

        if entity:
            result.entities.append({
                "id": entity[0], "name": entity[1],
                "type": entity[2], "description": entity[3],
            })

            # Depth-2 traversal
            visited = {entity[0]}
            neighbors = _get_neighbors(conn, entity[0])
            for n_id, n_name, n_type, n_desc, edge_desc in neighbors:
                if n_id not in visited:
                    visited.add(n_id)
                    result.entities.append({
                        "id": n_id, "name": n_name,
                        "type": n_type, "description": n_desc,
                    })
                    result.relationships.append({
                        "source": entity[1], "target": n_name,
                        "description": edge_desc,
                    })

                    # Depth 2
                    for n2_id, n2_name, n2_type, n2_desc, e2_desc in _get_neighbors(conn, n_id):
                        if n2_id not in visited:
                            visited.add(n2_id)
                            result.entities.append({
                                "id": n2_id, "name": n2_name,
                                "type": n2_type, "description": n2_desc,
                            })
                            result.relationships.append({
                                "source": n_name, "target": n2_name,
                                "description": e2_desc,
                            })

            # Community summary
            if entity[4]:
                comm = conn.execute(
                    "SELECT summary FROM communities WHERE id = ?",
                    (entity[4],),
                ).fetchone()
                if comm and comm[0]:
                    result.community_summary = comm[0]

            # Source chunks — use canonical entity ID for reliable matching
            # (entity_ids in chunks stores canonical IDs after graph build)
            for ent in result.entities:
                chunks = conn.execute(
                    """
                    SELECT c.note_path, c.text
                    FROM chunks c
                    WHERE EXISTS (
                        SELECT 1
                        FROM json_each(c.entity_ids)
                        WHERE json_each.value = ?
                    )
                    """,
                    (ent["id"],),
                ).fetchall()
                for path, text in chunks:
                    result.source_notes.append(path)
                    result.chunks.append({"note_path": path, "text": text[:200]})

        result.source_notes = list(set(result.source_notes))
        conn.close()

    except Exception:
        # Fallback to raw on any error
        return _raw_search(query, vault_path, start)

    result.query_time_ms = _elapsed(start)
    return result


def _global_search(
    query: str, db_path: str, vault_path: str, start: float, llm_client=None,
) -> SearchResult:
    """Global search: community similarity -> MAP -> REDUCE."""
    result = SearchResult(mode="global")

    if llm_client is None:
        import anthropic
        llm_client = anthropic.Anthropic()

    try:
        from sentence_transformers import SentenceTransformer

        model = SentenceTransformer("all-MiniLM-L6-v2")
        query_vec = model.encode(query)
        query_bytes = struct.pack(f"{len(query_vec)}f", *query_vec.tolist())

        conn = open_db(db_path)

        # Find relevant communities via embedding similarity
        rows = conn.execute(
            "SELECT community_id, distance FROM community_embeddings "
            "WHERE embedding MATCH ? ORDER BY distance LIMIT 20",
            (query_bytes,),
        ).fetchall()

        # Filter by threshold (distance < 1.4 roughly corresponds to cosine > 0.3)
        relevant = [(cid, dist) for cid, dist in rows if dist < 1.4]

        if not relevant:
            conn.close()
            result.query_time_ms = _elapsed(start)
            return result

        # Get community summaries
        communities = []
        for cid, dist in relevant:
            row = conn.execute(
                "SELECT id, summary FROM communities WHERE id = ?", (cid,)
            ).fetchone()
            if row and row[1]:
                communities.append({"id": row[0], "summary": row[1]})

        conn.close()

        if not communities:
            result.query_time_ms = _elapsed(start)
            return result

        # MAP phase: parallel partial answers
        def map_community(comm):
            prompt = MAP_PROMPT.format(
                community_summary=comm["summary"], query=query
            )
            try:
                resp = llm_client.messages.create(
                    model="claude-haiku-4-5-20241022",
                    max_tokens=300,
                    messages=[{"role": "user", "content": prompt}],
                )
                text = resp.content[0].text
                # Parse score
                score_match = re.search(r"SCORE:\s*(\d+)", text)
                score = int(score_match.group(1)) if score_match else 0
                answer = re.sub(r"SCORE:\s*\d+\s*", "", text).strip()
                return {"score": score, "answer": answer, "community_id": comm["id"]}
            except Exception:
                return {"score": 0, "answer": "", "community_id": comm["id"]}

        with ThreadPoolExecutor(max_workers=5) as executor:
            partial_results = list(executor.map(map_community, communities))

        # Filter and sort
        partial_results = [r for r in partial_results if r["score"] > 0]
        partial_results.sort(key=lambda x: x["score"], reverse=True)

        if not partial_results:
            result.query_time_ms = _elapsed(start)
            return result

        # REDUCE phase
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

        # Extract themes from partial results
        result.themes = [r["community_id"] for r in partial_results[:5]]

        # Collect source notes from relevant communities
        conn = open_db(db_path)
        for r in partial_results:
            cid = r["community_id"]
            if cid.startswith("L0"):
                col = "community_l0"
            elif cid.startswith("L2"):
                col = "community_l2"
            else:
                col = "community_l1"
            nodes = conn.execute(
                f"SELECT source_notes FROM nodes WHERE {col} = ?",
                (cid,),
            ).fetchall()
            for (sn,) in nodes:
                if sn:
                    import json
                    try:
                        for note in json.loads(sn):
                            result.source_notes.append(note)
                    except Exception:
                        pass
        conn.close()
        result.source_notes = list(set(result.source_notes))

    except Exception as e:
        result.global_answer = f"Error during global search: {e}"

    result.query_time_ms = _elapsed(start)
    return result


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

    # Outgoing edges
    rows = conn.execute(
        "SELECT n.id, n.name, n.type, n.description, e.description "
        "FROM edges e JOIN nodes n ON e.target_id = n.id "
        "WHERE e.source_id = ?",
        (node_id,),
    ).fetchall()
    neighbors.extend(rows)

    # Incoming edges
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
