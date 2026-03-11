"""Stage 4: Build knowledge graph with deduplication."""

import hashlib
import json
import sqlite3
from typing import List

from rapidfuzz import fuzz

from extractor import Entity, Relationship
from loader import Note


def _node_id(name: str) -> str:
    return hashlib.sha256(name.lower().encode()).hexdigest()[:12]


def _dedup_entities(entities: List[Entity], chunks_by_entity=None) -> tuple:
    """
    Deduplicate entities: case-insensitive exact match, then fuzzy match.
    Returns (deduped_nodes, name_to_canonical_id) where name_to_canonical_id maps
    every variant name seen to the canonical node ID it was merged into.
    """
    merged = {}  # canonical lowercase name -> {id, name, type, descriptions, source_notes}
    name_to_canonical_id = {}  # every variant lowercase name -> canonical node ID

    for e in entities:
        key = e.name.lower().strip()

        # Exact match
        if key in merged:
            merged[key]["descriptions"].append(e.description)
            if key not in name_to_canonical_id:
                name_to_canonical_id[key] = merged[key]["id"]
            # Collect source note from the chunk that produced this entity
            if chunks_by_entity and e.source_chunk_id in chunks_by_entity:
                note_path = chunks_by_entity[e.source_chunk_id]
                if note_path not in merged[key]["source_notes"]:
                    merged[key]["source_notes"].append(note_path)
            continue

        # Fuzzy match
        matched = False
        for existing_key in list(merged.keys()):
            if fuzz.ratio(key, existing_key) >= 85:
                merged[existing_key]["descriptions"].append(e.description)
                name_to_canonical_id[key] = merged[existing_key]["id"]
                if chunks_by_entity and e.source_chunk_id in chunks_by_entity:
                    note_path = chunks_by_entity[e.source_chunk_id]
                    if note_path not in merged[existing_key]["source_notes"]:
                        merged[existing_key]["source_notes"].append(note_path)
                matched = True
                break

        if not matched:
            node_id = _node_id(key)
            source_notes = []
            if chunks_by_entity and e.source_chunk_id in chunks_by_entity:
                source_notes = [chunks_by_entity[e.source_chunk_id]]
            merged[key] = {
                "id": node_id,
                "name": e.name,
                "type": e.type,
                "descriptions": [e.description],
                "source_notes": source_notes,
            }
            name_to_canonical_id[key] = node_id

    # Merge descriptions
    result = []
    for data in merged.values():
        desc = " | ".join(dict.fromkeys(data["descriptions"]))  # dedup preserving order
        result.append({
            "id": data["id"],
            "name": data["name"],
            "type": data["type"],
            "description": desc,
            "source_notes": json.dumps(data["source_notes"]),
        })

    return result, name_to_canonical_id


def build_graph(
    entities: List[Entity],
    relationships: List[Relationship],
    notes: List[Note],
    db_path: str,
    client,
    reindexed_note_paths: List[str] = None,
) -> None:
    """
    Build the knowledge graph:
    1. Purge stale graph data for reindexed notes
    2. Deduplicate entities
    3. Create wiki-link edges (weight=2.0)
    4. Calculate degree per node
    5. Persist to SQLite
    """
    conn = sqlite3.connect(db_path)

    # Purge stale nodes/edges for notes being reindexed so removed
    # entities don't linger in the graph after edits
    if reindexed_note_paths:
        for note_path in reindexed_note_paths:
            # P4: Remove this note from edge provenance; delete edge only if no sources remain
            edge_rows = conn.execute("SELECT id, source_note FROM edges").fetchall()
            for edge_id, sn_raw in edge_rows:
                if not sn_raw:
                    continue
                try:
                    sn_list = json.loads(sn_raw)
                except (json.JSONDecodeError, TypeError):
                    # Legacy single-string format
                    sn_list = [sn_raw] if sn_raw else []
                if note_path in sn_list:
                    remaining = [p for p in sn_list if p != note_path]
                    if not remaining:
                        conn.execute("DELETE FROM edges WHERE id = ?", (edge_id,))
                    else:
                        conn.execute("UPDATE edges SET source_note = ? WHERE id = ?",
                                     (json.dumps(remaining), edge_id))

            # Find node IDs whose only source is this note
            rows = conn.execute("SELECT id, source_notes FROM nodes").fetchall()
            for node_id, sn_json in rows:
                if not sn_json:
                    continue
                try:
                    sn_list = json.loads(sn_json)
                except Exception:
                    continue
                if note_path in sn_list:
                    remaining = [p for p in sn_list if p != note_path]
                    if not remaining:
                        # Node only came from this note — delete it and its edges
                        conn.execute("DELETE FROM edges WHERE source_id = ? OR target_id = ?", (node_id, node_id))
                        conn.execute("DELETE FROM nodes WHERE id = ?", (node_id,))
                    else:
                        # Node has other sources — rebuild description from surviving chunks
                        surviving_chunks = conn.execute(
                            "SELECT extraction_json FROM chunks WHERE note_path IN ({})".format(
                                ",".join("?" * len(remaining))
                            ),
                            remaining,
                        ).fetchall()
                        rebuilt_descs = []
                        node_name_lower = None
                        existing_node = conn.execute("SELECT name FROM nodes WHERE id = ?", (node_id,)).fetchone()
                        if existing_node:
                            node_name_lower = existing_node[0].lower().strip()
                        for (raw,) in surviving_chunks:
                            if not raw:
                                continue
                            try:
                                data = json.loads(raw)
                                for e in data.get("entities", []):
                                    if node_name_lower and e.get("name", "").lower().strip() == node_name_lower:
                                        if e.get("description") and e["description"] not in rebuilt_descs:
                                            rebuilt_descs.append(e["description"])
                            except (json.JSONDecodeError, TypeError):
                                continue
                        new_desc = " | ".join(rebuilt_descs) if rebuilt_descs else None
                        conn.execute("UPDATE nodes SET source_notes = ?, description = ? WHERE id = ?",
                                     (json.dumps(remaining), new_desc, node_id))
        conn.commit()

    # Build chunk_id → note_path map for source_notes population
    chunks_by_entity = {}
    chunk_rows = conn.execute("SELECT id, note_path FROM chunks").fetchall()
    for cid, npath in chunk_rows:
        chunks_by_entity[cid] = npath

    # 1. Deduplicate and insert nodes (with source_notes from chunks)
    deduped, name_to_canonical_id = _dedup_entities(entities, chunks_by_entity)
    for node in deduped:
        # P2: Merge with existing node data instead of blindly replacing
        existing = conn.execute(
            "SELECT source_notes, description FROM nodes WHERE id = ?",
            (node["id"],),
        ).fetchone()
        if existing:
            # Merge source_notes
            existing_sources = json.loads(existing[0]) if existing[0] else []
            new_sources = json.loads(node["source_notes"]) if node["source_notes"] else []
            merged_sources = list(dict.fromkeys(existing_sources + new_sources))
            node["source_notes"] = json.dumps(merged_sources)
            # Merge descriptions — append new parts not already present
            if existing[1]:
                existing_descs = set(existing[1].split(" | "))
                new_descs = node["description"].split(" | ")
                combined = list(existing_descs)
                for d in new_descs:
                    if d not in existing_descs:
                        combined.append(d)
                node["description"] = " | ".join(combined)

        conn.execute(
            "INSERT OR REPLACE INTO nodes (id, name, type, description, source_notes) "
            "VALUES (?, ?, ?, ?, ?)",
            (node["id"], node["name"], node["type"], node["description"],
             node["source_notes"]),
        )

    # P3: Update chunks' entity_ids to use canonical node IDs for reliable search joins
    for chunk_row in conn.execute("SELECT id, entity_ids FROM chunks").fetchall():
        chunk_id, raw_ids = chunk_row
        if not raw_ids or raw_ids == "[]":
            continue
        try:
            names = json.loads(raw_ids)
        except Exception:
            continue
        canonical_ids = [
            name_to_canonical_id.get(n.lower().strip(), n)
            for n in names
        ]
        conn.execute(
            "UPDATE chunks SET entity_ids = ? WHERE id = ?",
            (json.dumps(canonical_ids), chunk_id),
        )

    # 2. Insert relationship edges (resolve variant names to canonical IDs)
    edge_count = 0
    for rel in relationships:
        src_key = rel.source_name.lower().strip()
        tgt_key = rel.target_name.lower().strip()
        source_id = name_to_canonical_id.get(src_key, _node_id(src_key))
        target_id = name_to_canonical_id.get(tgt_key, _node_id(tgt_key))
        edge_id = hashlib.sha256(
            f"{source_id}:{target_id}:{rel.description}".encode()
        ).hexdigest()[:12]

        # Resolve source_note from the relationship's chunk
        source_note = chunks_by_entity.get(rel.source_chunk_id, "")

        # Only insert if both nodes exist
        src = conn.execute("SELECT 1 FROM nodes WHERE id = ?", (source_id,)).fetchone()
        tgt = conn.execute("SELECT 1 FROM nodes WHERE id = ?", (target_id,)).fetchone()
        if src and tgt:
            # Merge source_note list with existing edge data
            existing_edge = conn.execute(
                "SELECT source_note FROM edges WHERE id = ?", (edge_id,)
            ).fetchone()
            if existing_edge and existing_edge[0]:
                try:
                    existing_sources = json.loads(existing_edge[0])
                except (json.JSONDecodeError, TypeError):
                    existing_sources = [existing_edge[0]] if existing_edge[0] else []
                if source_note and source_note not in existing_sources:
                    existing_sources.append(source_note)
                source_note_json = json.dumps(existing_sources)
            else:
                source_note_json = json.dumps([source_note]) if source_note else "[]"

            conn.execute(
                "INSERT OR REPLACE INTO edges (id, source_id, target_id, description, weight, is_wiki_link, source_note) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (edge_id, source_id, target_id, rel.description, 1.0, 0, source_note_json),
            )
            edge_count += 1

    # 3. Wiki-links become edges with weight=2.0
    # Build a map of note filenames (without .md) to note titles for wiki-link resolution
    note_name_to_id = {}
    for note in notes:
        stem = note.path.rsplit("/", 1)[-1].replace(".md", "")
        note_name_to_id[stem.lower()] = _node_id(stem.lower())
        # Also create nodes for wiki-link targets if they don't exist
        node_exists = conn.execute(
            "SELECT 1 FROM nodes WHERE id = ?", (_node_id(stem.lower()),)
        ).fetchone()
        if not node_exists:
            conn.execute(
                "INSERT OR REPLACE INTO nodes (id, name, type, description, source_notes) "
                "VALUES (?, ?, ?, ?, ?)",
                (_node_id(stem.lower()), stem, "concept",
                 f"Note: {note.title}", json.dumps([note.path])),
            )

    for note in notes:
        source_stem = note.path.rsplit("/", 1)[-1].replace(".md", "").lower()
        source_node_id = _node_id(source_stem)

        for link in note.outgoing_links:
            target_link = link.lower().strip()
            target_node_id = _node_id(target_link)

            # Ensure target node exists
            tgt = conn.execute(
                "SELECT 1 FROM nodes WHERE id = ?", (target_node_id,)
            ).fetchone()
            if not tgt:
                conn.execute(
                    "INSERT OR REPLACE INTO nodes (id, name, type, description, source_notes) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (target_node_id, link, "concept",
                     f"Referenced via wiki-link from {note.title}", "[]"),
                )

            edge_id = hashlib.sha256(
                f"wiki:{source_node_id}:{target_node_id}".encode()
            ).hexdigest()[:12]

            # Merge source_note list for wiki-link edges
            existing_wiki = conn.execute(
                "SELECT source_note FROM edges WHERE id = ?", (edge_id,)
            ).fetchone()
            if existing_wiki and existing_wiki[0]:
                try:
                    wiki_sources = json.loads(existing_wiki[0])
                except (json.JSONDecodeError, TypeError):
                    wiki_sources = [existing_wiki[0]] if existing_wiki[0] else []
                if note.path not in wiki_sources:
                    wiki_sources.append(note.path)
                wiki_source_json = json.dumps(wiki_sources)
            else:
                wiki_source_json = json.dumps([note.path])

            conn.execute(
                "INSERT OR REPLACE INTO edges (id, source_id, target_id, description, weight, is_wiki_link, source_note) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (edge_id, source_node_id, target_node_id,
                 f"Wiki-link from {note.title}", 2.0, 1, wiki_source_json),
            )

    # 4. Calculate degree for each node
    for row in conn.execute("SELECT id FROM nodes").fetchall():
        node_id = row[0]
        degree = conn.execute(
            "SELECT COUNT(*) FROM edges WHERE source_id = ? OR target_id = ?",
            (node_id, node_id),
        ).fetchone()[0]
        conn.execute("UPDATE nodes SET degree = ? WHERE id = ?", (degree, node_id))

    conn.commit()
    conn.close()
