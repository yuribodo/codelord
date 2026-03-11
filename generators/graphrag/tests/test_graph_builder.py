import sqlite3
from unittest.mock import MagicMock

import pytest

from helpers import make_note
from extractor import Entity, Relationship
from graph_builder import build_graph


ENTITIES_FIXTURE = [
    Entity("JWT", "technology", "JSON Web Token", "chunk-001"),
    Entity("Redis", "technology", "In-memory cache", "chunk-002"),
    Entity("PostgreSQL", "technology", "Relational database", "chunk-003"),
    Entity("jwt", "technology", "JWT for auth", "chunk-004"),  # duplicate of JWT
]

RELS_FIXTURE = [
    Relationship("JWT", "Redis", "JWT tokens cached", "chunk-001"),
    Relationship("Redis", "PostgreSQL", "Redis as L2 cache", "chunk-002"),
]

NOTES_WITH_LINKS = [
    make_note(
        "# Auth\n\nUse [[cache-redis]] for sessions.",
        title="Auth Pattern",
        links=["cache-redis"],
    ),
    make_note(
        "# Cache\n\nRedis for [[auth-jwt]] validation.",
        title="Cache Redis",
        links=["auth-jwt"],
    ),
]


def test_graph_builder_creates_nodes(temp_db):
    build_graph(ENTITIES_FIXTURE, RELS_FIXTURE, [], temp_db, MagicMock())
    conn = sqlite3.connect(temp_db)
    count = conn.execute("SELECT COUNT(*) FROM nodes").fetchone()[0]
    conn.close()
    assert count == 3


def test_graph_builder_deduplicates_case_insensitive(temp_db):
    build_graph(ENTITIES_FIXTURE, [], [], temp_db, MagicMock())
    conn = sqlite3.connect(temp_db)
    jwt_nodes = conn.execute(
        "SELECT * FROM nodes WHERE LOWER(name) = 'jwt'"
    ).fetchall()
    conn.close()
    assert len(jwt_nodes) == 1


def test_wiki_links_become_edges(temp_db):
    build_graph([], [], NOTES_WITH_LINKS, temp_db, MagicMock())
    conn = sqlite3.connect(temp_db)
    wiki_edges = conn.execute(
        "SELECT weight, is_wiki_link FROM edges WHERE is_wiki_link = 1"
    ).fetchall()
    conn.close()
    assert len(wiki_edges) >= 1
    assert all(e[0] == 2.0 for e in wiki_edges)


def test_graph_builder_calculates_degree(temp_db):
    build_graph(ENTITIES_FIXTURE[:3], RELS_FIXTURE, [], temp_db, MagicMock())
    conn = sqlite3.connect(temp_db)
    jwt_degree = conn.execute(
        "SELECT degree FROM nodes WHERE name = 'JWT'"
    ).fetchone()[0]
    conn.close()
    assert jwt_degree > 0


def test_graph_builder_is_idempotent(temp_db):
    build_graph(ENTITIES_FIXTURE[:3], RELS_FIXTURE, [], temp_db, MagicMock())
    build_graph(ENTITIES_FIXTURE[:3], RELS_FIXTURE, [], temp_db, MagicMock())
    conn = sqlite3.connect(temp_db)
    count = conn.execute("SELECT COUNT(*) FROM nodes").fetchone()[0]
    conn.close()
    assert count == 3
