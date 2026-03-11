"""Stage 7: Generate embeddings for entities, communities, and chunks."""

import hashlib
import sqlite3
import struct

import numpy as np


def _serialize_vector(vec) -> bytes:
    """Serialize a numpy vector to bytes for sqlite-vec."""
    return struct.pack(f"{len(vec)}f", *vec.tolist())


def embed_all(db_path: str) -> None:
    """
    Embed entity descriptions, community summaries, and chunk texts.
    Uses sentence-transformers all-MiniLM-L6-v2 (384 dims).
    Idempotent: skips already-embedded items.
    """
    from sentence_transformers import SentenceTransformer

    import sqlite_vec

    model = SentenceTransformer("all-MiniLM-L6-v2")
    conn = sqlite3.connect(db_path)
    conn.enable_load_extension(True)
    sqlite_vec.load(conn)

    # 1. Entity embeddings
    _embed_table(
        conn, model,
        source_query="SELECT id, description FROM nodes WHERE description IS NOT NULL",
        vec_table="entity_embeddings",
        id_column="entity_id",
    )

    # 2. Community embeddings
    _embed_table(
        conn, model,
        source_query="SELECT id, summary FROM communities WHERE summary IS NOT NULL AND summary != ''",
        vec_table="community_embeddings",
        id_column="community_id",
    )

    # 3. Chunk embeddings
    _embed_table(
        conn, model,
        source_query="SELECT id, text FROM chunks WHERE text IS NOT NULL",
        vec_table="chunk_embeddings",
        id_column="chunk_id",
    )

    conn.close()


def _embed_table(
    conn, model, source_query: str, vec_table: str, id_column: str,
    batch_size: int = 64,
) -> None:
    """Embed rows from a source table into a vec0 virtual table."""
    rows = conn.execute(source_query).fetchall()

    # Build map of current source texts by ID
    source_texts = {rid: text for rid, text in rows}

    # Find which IDs are already embedded and check for stale vectors
    existing_ids = set()
    stale_ids = set()
    try:
        for (eid,) in conn.execute(f"SELECT {id_column} FROM {vec_table}"):
            existing_ids.add(eid)
    except sqlite3.OperationalError:
        pass

    # Detect stale embeddings: ID exists but source text changed
    # We track a content hash in a helper table to detect changes
    conn.execute(f"""
        CREATE TABLE IF NOT EXISTS _embed_hashes_{vec_table} (
            id TEXT PRIMARY KEY,
            text_hash TEXT
        )
    """)
    for rid, text in rows:
        if rid in existing_ids:
            current_hash = hashlib.sha256(text.encode()).hexdigest()[:16]
            stored = conn.execute(
                f"SELECT text_hash FROM _embed_hashes_{vec_table} WHERE id = ?", (rid,)
            ).fetchone()
            if stored and stored[0] != current_hash:
                stale_ids.add(rid)

    # Delete orphan embeddings: IDs in vec table but not in source table
    orphan_ids = existing_ids - set(source_texts.keys())
    for oid in orphan_ids:
        conn.execute(f"DELETE FROM {vec_table} WHERE {id_column} = ?", (oid,))
        conn.execute(f"DELETE FROM _embed_hashes_{vec_table} WHERE id = ?", (oid,))

    # Delete stale embeddings so they get re-embedded
    for sid in stale_ids:
        conn.execute(f"DELETE FROM {vec_table} WHERE {id_column} = ?", (sid,))
    if stale_ids or orphan_ids:
        conn.commit()

    if not rows:
        return

    # Filter to new + stale items
    to_embed = [(rid, text) for rid, text in rows if rid not in existing_ids or rid in stale_ids]
    if not to_embed:
        return

    # Batch encode
    ids = [r[0] for r in to_embed]
    texts = [r[1] for r in to_embed]

    for i in range(0, len(texts), batch_size):
        batch_texts = texts[i : i + batch_size]
        batch_ids = ids[i : i + batch_size]

        vectors = model.encode(batch_texts, show_progress_bar=False)

        for item_id, vec in zip(batch_ids, vectors):
            conn.execute(
                f"INSERT INTO {vec_table} ({id_column}, embedding) VALUES (?, ?)",
                (item_id, _serialize_vector(vec)),
            )

    # Update content hashes for all embedded items
    for item_id, text in to_embed:
        h = hashlib.sha256(text.encode()).hexdigest()[:16]
        conn.execute(
            f"INSERT OR REPLACE INTO _embed_hashes_{vec_table} (id, text_hash) VALUES (?, ?)",
            (item_id, h),
        )

    conn.commit()
