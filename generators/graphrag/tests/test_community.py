import random
import shutil
import sqlite3

import pytest

from community import detect_communities


def insert_test_graph(db_path: str, n_nodes: int = 20, n_edges: int = 35):
    """Insert a synthetic graph with known community structure."""
    conn = sqlite3.connect(db_path)
    rng = random.Random(42)

    # 3 groups of strongly internally connected nodes
    for i in range(n_nodes):
        group = i // (n_nodes // 3)
        conn.execute(
            "INSERT INTO nodes (id, name, type, description) VALUES (?,?,?,?)",
            (f"node-{i}", f"Concept {i}", "concept",
             f"Description of concept {i} in group {group}"),
        )

    # Dense edges within groups, sparse between groups
    edge_id = 0
    for i in range(n_nodes):
        for j in range(i + 1, n_nodes):
            same_group = (i // (n_nodes // 3)) == (j // (n_nodes // 3))
            if (same_group and rng.random() < 0.8) or \
               (not same_group and rng.random() < 0.05):
                conn.execute(
                    "INSERT INTO edges (id, source_id, target_id, weight) VALUES (?,?,?,?)",
                    (f"edge-{edge_id}", f"node-{i}", f"node-{j}", 1.0),
                )
                edge_id += 1

    conn.commit()
    conn.close()


def test_detect_communities_produces_3_levels(temp_db):
    insert_test_graph(temp_db)
    detect_communities(temp_db)

    conn = sqlite3.connect(temp_db)
    levels = {r[0] for r in conn.execute(
        "SELECT DISTINCT level FROM communities"
    ).fetchall()}
    conn.close()
    assert levels == {0, 1, 2}


def test_all_nodes_assigned_to_community(temp_db):
    insert_test_graph(temp_db)
    detect_communities(temp_db)

    conn = sqlite3.connect(temp_db)
    unassigned = conn.execute(
        "SELECT COUNT(*) FROM nodes WHERE community_l1 IS NULL"
    ).fetchone()[0]
    conn.close()
    assert unassigned == 0


def test_community_hierarchy_is_consistent(temp_db):
    insert_test_graph(temp_db)
    detect_communities(temp_db)

    conn = sqlite3.connect(temp_db)
    l1_communities = conn.execute(
        "SELECT id, parent_id FROM communities WHERE level = 1"
    ).fetchall()

    for comm_id, parent_id in l1_communities:
        if parent_id:
            parent = conn.execute(
                "SELECT level FROM communities WHERE id = ?", (parent_id,)
            ).fetchone()
            assert parent is not None
            assert parent[0] == 0

    conn.close()


def test_community_detection_is_reproducible(temp_db, tmp_path):
    insert_test_graph(temp_db)

    db2_path = str(tmp_path / "index2.db")
    shutil.copy(temp_db, db2_path)

    detect_communities(temp_db)
    detect_communities(db2_path)

    conn1 = sqlite3.connect(temp_db)
    conn2 = sqlite3.connect(db2_path)

    count1 = conn1.execute(
        "SELECT COUNT(*) FROM communities WHERE level=1"
    ).fetchone()[0]
    count2 = conn2.execute(
        "SELECT COUNT(*) FROM communities WHERE level=1"
    ).fetchone()[0]

    assert count1 == count2
    conn1.close()
    conn2.close()
