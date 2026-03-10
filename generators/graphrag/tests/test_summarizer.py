import sqlite3
from unittest.mock import MagicMock

import pytest

from summarizer import summarize_all_communities


def _setup_communities(db_path):
    """Insert test nodes and communities for summarization."""
    conn = sqlite3.connect(db_path)

    # Insert nodes in L2 communities
    for i in range(6):
        comm = f"L2-{i // 2}"
        conn.execute(
            "INSERT INTO nodes (id, name, type, description, community_l2, community_l1, community_l0) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (f"n{i}", f"Entity{i}", "concept", f"Description of entity {i}",
             comm, f"L1-{i // 3}", "L0-0"),
        )

    # Insert edges
    conn.execute(
        "INSERT INTO edges (id, source_id, target_id, description, weight) "
        "VALUES ('e1', 'n0', 'n1', 'relates to', 1.0)"
    )

    # Insert communities
    for i in range(3):
        conn.execute(
            "INSERT INTO communities (id, level, parent_id, node_count) VALUES (?, ?, ?, ?)",
            (f"L2-{i}", 2, f"L1-{i // 2}", 2),
        )
    for i in range(2):
        conn.execute(
            "INSERT INTO communities (id, level, parent_id, node_count) VALUES (?, ?, ?, ?)",
            (f"L1-{i}", 1, "L0-0", 3),
        )
    conn.execute(
        "INSERT INTO communities (id, level, parent_id, node_count) VALUES (?, ?, ?, ?)",
        ("L0-0", 0, None, 6),
    )

    conn.commit()
    conn.close()


def test_summarizer_writes_summaries_to_all_communities(temp_db):
    _setup_communities(temp_db)

    client = MagicMock()
    client.messages.create.return_value = MagicMock(
        content=[MagicMock(text="This cluster covers key development patterns.")]
    )

    summarize_all_communities(temp_db, client)

    conn = sqlite3.connect(temp_db)
    empty = conn.execute(
        "SELECT COUNT(*) FROM communities WHERE summary IS NULL OR summary = ''"
    ).fetchone()[0]
    conn.close()
    assert empty == 0


def test_summarizer_processes_leaves_before_parents(temp_db):
    _setup_communities(temp_db)

    call_order = []
    client = MagicMock()

    def track_call(*args, **kwargs):
        messages = kwargs.get("messages", [])
        if messages:
            content = messages[0]["content"]
            if "sub-cluster" in content.lower() or "Sub-cluster" in content:
                call_order.append("parent")
            else:
                call_order.append("leaf")
        return MagicMock(content=[MagicMock(text="Summary text.")])

    client.messages.create.side_effect = track_call

    summarize_all_communities(temp_db, client)

    # Leaves should come before parents
    if "leaf" in call_order and "parent" in call_order:
        first_leaf = call_order.index("leaf")
        first_parent = call_order.index("parent")
        assert first_leaf < first_parent


def test_summarizer_includes_entity_data_in_prompt(temp_db):
    _setup_communities(temp_db)

    client = MagicMock()
    client.messages.create.return_value = MagicMock(
        content=[MagicMock(text="Summary.")]
    )

    summarize_all_communities(temp_db, client)

    # Check that at least one call includes entity names
    calls = client.messages.create.call_args_list
    all_prompts = " ".join(
        str(c) for c in calls
    )
    assert "Entity" in all_prompts


def test_summarizer_is_idempotent(temp_db):
    _setup_communities(temp_db)

    client = MagicMock()
    client.messages.create.return_value = MagicMock(
        content=[MagicMock(text="Summary text.")]
    )

    summarize_all_communities(temp_db, client)
    first_count = client.messages.create.call_count

    summarize_all_communities(temp_db, client)
    second_count = client.messages.create.call_count

    # Second run should not make additional calls
    assert second_count == first_count
