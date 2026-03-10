import pytest
from pathlib import Path
from unittest.mock import MagicMock

from conftest import VAULT_DIR
from query import search, classify_query


# -- Classification tests --

@pytest.mark.parametrize("query,expected_mode", [
    ("how does JWT work", "local"),
    ("what is Redis used for", "local"),
    ("summarize my security patterns", "global"),
    ("what are my main architectural themes", "global"),
    ("overall approach to caching", "global"),
    ("how do I approach error handling", "global"),
])
def test_query_classification(query, expected_mode, temp_db):
    import sqlite3
    # Insert some known entities for classification
    conn = sqlite3.connect(temp_db)
    conn.execute(
        "INSERT INTO nodes (id, name, type, description) VALUES (?,?,?,?)",
        ("n1", "JWT", "technology", "JSON Web Token"),
    )
    conn.execute(
        "INSERT INTO nodes (id, name, type, description) VALUES (?,?,?,?)",
        ("n2", "Redis", "technology", "In-memory cache"),
    )
    conn.commit()
    conn.close()

    mode = classify_query(query, temp_db)
    assert mode == expected_mode


# -- Raw fallback --

def test_raw_mode_works_without_index(tmp_path, temp_vault):
    result = search(
        "JWT",
        vault_path=temp_vault,
        db_path=str(tmp_path / "nonexistent.db"),
        mode="raw",
    )
    assert result is not None
    assert result.mode == "raw"
    assert len(result.source_notes) > 0


def test_raw_search_finds_matching_notes(temp_vault):
    result = search(
        "Redis",
        vault_path=temp_vault,
        db_path="nonexistent.db",
        mode="raw",
    )
    assert any("cache-redis" in note for note in result.source_notes)


# -- Local search (requires populated DB) --

def test_local_search_returns_result(temp_db, temp_vault):
    """Local search with minimal DB returns a result (may be empty)."""
    import sqlite3
    conn = sqlite3.connect(temp_db)
    conn.execute(
        "INSERT INTO nodes (id, name, type, description, community_l1) VALUES (?,?,?,?,?)",
        ("n1", "JWT", "technology", "JSON Web Token for auth", "L1-0"),
    )
    conn.execute(
        "INSERT INTO communities (id, level, summary, node_count) VALUES (?,?,?,?)",
        ("L1-0", 1, "Security cluster about authentication", 1),
    )
    conn.commit()
    conn.close()

    result = search("JWT", temp_vault, db_path=temp_db, mode="local")
    assert result.mode in ["local", "raw"]


# -- Global search (mocked LLM) --

def test_global_search_with_mock(temp_db, temp_vault):
    """Global search with mocked LLM returns a synthesized answer."""
    mock_client = MagicMock()
    mock_client.messages.create.return_value = MagicMock(
        content=[MagicMock(
            text="SCORE: 85\nYour vault shows strong security patterns."
        )]
    )

    result = search(
        "what are my main patterns",
        vault_path=temp_vault,
        db_path=temp_db,
        mode="global",
        llm_client=mock_client,
    )
    assert result.mode == "global"


def test_auto_mode_falls_back_without_index(temp_vault, tmp_path):
    """Auto mode gracefully falls back to raw if no index."""
    result = search(
        "JWT",
        vault_path=temp_vault,
        db_path=str(tmp_path / "nonexistent.db"),
        mode="auto",
    )
    assert result.mode == "raw"
