"""Shared database schema for GraphRAG index."""

import sqlite3

SCHEMA_VERSION = "1.0"


def open_db(db_path: str) -> sqlite3.Connection:
    """Open a SQLite connection with sqlite-vec loaded."""
    import sqlite_vec

    conn = sqlite3.connect(db_path)
    conn.enable_load_extension(True)
    sqlite_vec.load(conn)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def create_schema(db_path: str) -> None:
    """Create all tables (structural + vec0 virtual tables)."""
    conn = open_db(db_path)

    conn.executescript("""
        CREATE TABLE IF NOT EXISTS nodes (
            id          TEXT PRIMARY KEY,
            name        TEXT NOT NULL,
            type        TEXT,
            description TEXT,
            source_notes TEXT,
            degree      INTEGER DEFAULT 0,
            community_l0 TEXT,
            community_l1 TEXT,
            community_l2 TEXT
        );

        CREATE TABLE IF NOT EXISTS edges (
            id          TEXT PRIMARY KEY,
            source_id   TEXT REFERENCES nodes(id),
            target_id   TEXT REFERENCES nodes(id),
            description TEXT,
            weight      REAL DEFAULT 1.0,
            is_wiki_link INTEGER DEFAULT 0,
            source_note TEXT
        );

        CREATE TABLE IF NOT EXISTS communities (
            id          TEXT PRIMARY KEY,
            level       INTEGER,
            parent_id   TEXT,
            summary     TEXT,
            node_count  INTEGER,
            token_count INTEGER
        );

        CREATE TABLE IF NOT EXISTS chunks (
            id              TEXT PRIMARY KEY,
            note_path       TEXT,
            note_title      TEXT,
            text            TEXT,
            position        INTEGER,
            entity_ids      TEXT,
            extraction_json TEXT
        );

        CREATE TABLE IF NOT EXISTS index_meta (
            key   TEXT PRIMARY KEY,
            value TEXT
        );
    """)

    # Create vec0 virtual tables for vector search
    try:
        conn.execute("""
            CREATE VIRTUAL TABLE IF NOT EXISTS entity_embeddings USING vec0(
                entity_id TEXT PRIMARY KEY,
                embedding FLOAT[384]
            )
        """)
        conn.execute("""
            CREATE VIRTUAL TABLE IF NOT EXISTS community_embeddings USING vec0(
                community_id TEXT PRIMARY KEY,
                embedding FLOAT[384]
            )
        """)
        conn.execute("""
            CREATE VIRTUAL TABLE IF NOT EXISTS chunk_embeddings USING vec0(
                chunk_id TEXT PRIMARY KEY,
                embedding FLOAT[384]
            )
        """)
    except sqlite3.OperationalError as e:
        if "already exists" in str(e):
            pass
        else:
            raise

    # Migrate: add source_note column to edges if missing (existing DBs)
    cols = {row[1] for row in conn.execute("PRAGMA table_info(edges)").fetchall()}
    if "source_note" not in cols:
        conn.execute("ALTER TABLE edges ADD COLUMN source_note TEXT")

    conn.execute(
        "INSERT OR REPLACE INTO index_meta (key, value) VALUES ('schema_version', ?)",
        (SCHEMA_VERSION,),
    )
    conn.commit()
    conn.close()
