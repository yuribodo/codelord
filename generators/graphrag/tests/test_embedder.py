import sqlite3
import struct

import numpy as np
import pytest

from db_schema import open_db


def insert_nodes_and_communities(db_path: str):
    conn = sqlite3.connect(db_path)
    conn.execute(
        "INSERT INTO nodes (id, name, description) VALUES (?,?,?)",
        ("n1", "JWT", "JSON Web Token for auth"),
    )
    conn.execute(
        "INSERT INTO nodes (id, name, description) VALUES (?,?,?)",
        ("n2", "Redis", "In-memory cache"),
    )
    conn.execute(
        "INSERT INTO communities (id, level, summary) VALUES (?,?,?)",
        ("c1", 1, "Security cluster: JWT and session management"),
    )
    conn.execute(
        "INSERT INTO chunks (id, note_path, text, position) VALUES (?,?,?,?)",
        ("ch1", "auth.md", "JWT is used for stateless auth", 0),
    )
    conn.commit()
    conn.close()


def test_embedder_creates_entity_vectors(temp_db):
    from embedder import embed_all

    insert_nodes_and_communities(temp_db)
    embed_all(temp_db)

    conn = open_db(temp_db)
    count = conn.execute("SELECT COUNT(*) FROM entity_embeddings").fetchone()[0]
    conn.close()
    assert count == 2


def test_embedder_creates_384_dim_vectors(temp_db):
    from embedder import embed_all

    insert_nodes_and_communities(temp_db)
    embed_all(temp_db)

    conn = open_db(temp_db)
    row = conn.execute("SELECT embedding FROM entity_embeddings LIMIT 1").fetchone()
    conn.close()

    vector = np.frombuffer(row[0], dtype=np.float32)
    assert vector.shape == (384,)


def test_embedder_similar_texts_have_high_cosine_similarity():
    from sentence_transformers import SentenceTransformer

    model = SentenceTransformer("all-MiniLM-L6-v2")
    v1 = model.encode("JWT auth")
    v2 = model.encode("JWT authentication")

    cosine_sim = np.dot(v1, v2) / (np.linalg.norm(v1) * np.linalg.norm(v2))
    assert cosine_sim > 0.85


def test_embedder_is_idempotent(temp_db):
    from embedder import embed_all

    insert_nodes_and_communities(temp_db)
    embed_all(temp_db)
    embed_all(temp_db)

    conn = open_db(temp_db)
    count = conn.execute("SELECT COUNT(*) FROM entity_embeddings").fetchone()[0]
    conn.close()
    assert count == 2
