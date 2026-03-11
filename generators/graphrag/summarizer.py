"""Stage 6: Generate community summaries via LLM."""

import sqlite3


LEAF_PROMPT = """You are summarizing a cluster of related knowledge from a software developer's personal vault.

Entities in this cluster:
{entity_summaries}

Key relationships:
{relationship_summaries}

Write a single paragraph (max 200 words) describing:
1. The central theme that connects these entities
2. The key patterns or decisions represented
3. How these concepts relate to each other

Write for a developer who wants to quickly understand what knowledge lives in this cluster.
Be concrete and specific — avoid generic descriptions."""

PARENT_PROMPT = """You are creating a higher-level summary from sub-cluster summaries in a developer's knowledge vault.

Sub-cluster summaries:
{child_summaries}

Write a single paragraph (max 150 words) describing the overarching theme
that connects all these sub-clusters. Focus on the big picture — what domain
of knowledge does this collection represent? Be concrete, not generic."""


def summarize_all_communities(db_path: str, client) -> None:
    """
    Generate summaries bottom-up: L2 (leaves) -> L1 -> L0.
    Idempotent: skips communities with existing summary.
    """
    conn = sqlite3.connect(db_path)

    # Process levels bottom-up
    for level in [2, 1, 0]:
        communities = conn.execute(
            "SELECT id FROM communities WHERE level = ? AND (summary IS NULL OR summary = '')",
            (level,),
        ).fetchall()

        for (comm_id,) in communities:
            if level == 2:
                summary = _summarize_leaf(conn, comm_id, client)
            else:
                summary = _summarize_parent(conn, comm_id, client)

            if summary:
                # Count tokens roughly
                token_count = len(summary.split())
                conn.execute(
                    "UPDATE communities SET summary = ?, token_count = ? WHERE id = ?",
                    (summary, token_count, comm_id),
                )
                conn.commit()

    conn.close()


def build_leaf_prompt(conn, comm_id: str) -> str:
    """Build the summarization prompt for a leaf community. Returns None if no entities."""
    entities = conn.execute(
        "SELECT name, type, description FROM nodes WHERE community_l2 = ?",
        (comm_id,),
    ).fetchall()

    if not entities:
        return None

    entity_summaries = "\n".join(
        f"- {name} ({etype}): {desc}" for name, etype, desc in entities
    )

    entity_ids = [
        r[0] for r in conn.execute(
            "SELECT id FROM nodes WHERE community_l2 = ?", (comm_id,)
        ).fetchall()
    ]
    placeholders = ",".join("?" * len(entity_ids))
    edges = conn.execute(
        f"SELECT n1.name, n2.name, e.description FROM edges e "
        f"JOIN nodes n1 ON e.source_id = n1.id "
        f"JOIN nodes n2 ON e.target_id = n2.id "
        f"WHERE e.source_id IN ({placeholders}) AND e.target_id IN ({placeholders})",
        entity_ids + entity_ids,
    ).fetchall()

    relationship_summaries = "\n".join(
        f"- {src} -> {tgt}: {desc}" for src, tgt, desc in edges
    ) if edges else "No direct relationships within this cluster."

    return LEAF_PROMPT.format(
        entity_summaries=entity_summaries,
        relationship_summaries=relationship_summaries,
    )


def build_parent_prompt(conn, comm_id: str) -> str:
    """Build the summarization prompt for a parent community. Falls back to leaf if no children."""
    children = conn.execute(
        "SELECT summary FROM communities WHERE parent_id = ? AND summary IS NOT NULL",
        (comm_id,),
    ).fetchall()

    if not children:
        return build_leaf_prompt(conn, comm_id)

    child_summaries = "\n\n".join(
        f"Sub-cluster {i+1}: {summary}" for i, (summary,) in enumerate(children)
    )

    return PARENT_PROMPT.format(child_summaries=child_summaries)


def _summarize_leaf(conn, comm_id: str, client) -> str:
    """Summarize a leaf community (L2) using its entities and edges."""
    prompt = build_leaf_prompt(conn, comm_id)
    if not prompt:
        return None
    response = client.messages.create(
        model="claude-sonnet-4-6-20250514",
        max_tokens=500,
        messages=[{"role": "user", "content": prompt}],
    )
    return response.content[0].text


def _summarize_parent(conn, comm_id: str, client) -> str:
    """Summarize a parent community using child summaries."""
    prompt = build_parent_prompt(conn, comm_id)
    if not prompt:
        return None
    response = client.messages.create(
        model="claude-sonnet-4-6-20250514",
        max_tokens=400,
        messages=[{"role": "user", "content": prompt}],
    )
    return response.content[0].text
