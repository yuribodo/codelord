"""Stage 5: Community detection using Leiden algorithm."""

import hashlib
import sqlite3
from typing import Dict, List, Tuple

import igraph as ig
import leidenalg


RESOLUTIONS = [
    (0, 0.3),   # L0: coarse (5-10 communities)
    (1, 1.0),   # L1: medium (20-40 communities)
    (2, 2.0),   # L2: fine (60-100 communities)
]


def detect_communities(db_path: str) -> None:
    """
    Run Leiden community detection at 3 resolution levels.
    Updates community_l0/l1/l2 on each node.
    Writes hierarchy to communities table.
    """
    conn = sqlite3.connect(db_path)

    # Load nodes and edges (ordered for deterministic Leiden)
    nodes = conn.execute("SELECT id, name FROM nodes ORDER BY id").fetchall()
    edges = conn.execute(
        "SELECT source_id, target_id, weight FROM edges ORDER BY source_id, target_id"
    ).fetchall()

    # Clear existing communities before any path
    conn.execute("DELETE FROM communities")

    if len(nodes) < 2:
        # Trivial graph: single community per level
        if nodes:
            _handle_small_graph(conn, nodes)
        conn.commit()
        conn.close()
        return

    # Build igraph
    node_ids = [n[0] for n in nodes]
    node_idx = {nid: i for i, nid in enumerate(node_ids)}

    g = ig.Graph(n=len(nodes), directed=False)
    g.vs["db_id"] = node_ids
    g.vs["name"] = [n[1] for n in nodes]

    valid_edges = []
    weights = []
    for src, tgt, w in edges:
        if src in node_idx and tgt in node_idx:
            valid_edges.append((node_idx[src], node_idx[tgt]))
            weights.append(w or 1.0)

    if valid_edges:
        g.add_edges(valid_edges)
        g.es["weight"] = weights

    # Run Leiden at each resolution
    community_assignments = {}  # level -> {node_db_id: community_id}

    for level, resolution in RESOLUTIONS:
        partition = leidenalg.find_partition(
            g,
            leidenalg.RBConfigurationVertexPartition,
            resolution_parameter=resolution,
            weights="weight" if valid_edges else None,
            seed=42,
        )

        level_communities = {}
        community_nodes = {}  # community_idx -> [node_ids]

        for node_i, comm_idx in enumerate(partition.membership):
            db_id = node_ids[node_i]
            comm_id = f"L{level}-{comm_idx}"
            level_communities[db_id] = comm_id
            community_nodes.setdefault(comm_id, []).append(db_id)

        community_assignments[level] = level_communities

        # Write communities to table
        for comm_id, member_ids in community_nodes.items():
            parent_id = None
            if level > 0:
                # Find parent: majority community at level-1 for this community's nodes
                parent_id = _find_parent(
                    member_ids, community_assignments.get(level - 1, {})
                )

            conn.execute(
                "INSERT OR REPLACE INTO communities (id, level, parent_id, node_count) "
                "VALUES (?, ?, ?, ?)",
                (comm_id, level, parent_id, len(member_ids)),
            )

    # Update nodes with community assignments
    for node_id in node_ids:
        l0 = community_assignments.get(0, {}).get(node_id)
        l1 = community_assignments.get(1, {}).get(node_id)
        l2 = community_assignments.get(2, {}).get(node_id)
        conn.execute(
            "UPDATE nodes SET community_l0 = ?, community_l1 = ?, community_l2 = ? "
            "WHERE id = ?",
            (l0, l1, l2, node_id),
        )

    conn.commit()
    conn.close()


def _find_parent(
    member_ids: List[str], parent_assignments: Dict[str, str]
) -> str:
    """Find the most common parent community for a set of nodes."""
    if not parent_assignments:
        return None
    counts = {}
    for nid in member_ids:
        parent = parent_assignments.get(nid)
        if parent:
            counts[parent] = counts.get(parent, 0) + 1
    if not counts:
        return None
    return max(counts, key=counts.get)


def _handle_small_graph(conn, nodes: List[Tuple]) -> None:
    """Handle graphs with < 2 nodes: put all in one community per level."""
    for level, _ in RESOLUTIONS:
        comm_id = f"L{level}-0"
        conn.execute(
            "INSERT OR REPLACE INTO communities (id, level, parent_id, node_count) "
            "VALUES (?, ?, ?, ?)",
            (comm_id, level, f"L{level-1}-0" if level > 0 else None, len(nodes)),
        )
        for node_id, _ in nodes:
            col = f"community_l{level}"
            conn.execute(
                f"UPDATE nodes SET {col} = ? WHERE id = ?",
                (comm_id, node_id),
            )
