"""Pipeline orchestrator: connects all 7 stages with checkpointing."""

import json
import os
import shutil
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

from db_schema import create_schema

BRIDGE_EXIT_CODE = 42


class PipelineError(Exception):
    """Raised when the pipeline cannot proceed."""
    pass


class BridgeHandoffRequired(Exception):
    """Raised when bridge mode needs Claude Code to process prompts."""
    pass


@dataclass
class PipelineResult:
    success: bool = False
    notes_processed: int = 0
    entities_created: int = 0
    communities_created: int = 0
    stages_completed: List[str] = field(default_factory=list)


STAGES = ["load", "chunk", "extract", "build_graph", "community", "summarize", "embed"]


def run_pipeline(
    vault_path: str,
    output_dir: str,
    llm_client=None,
    incremental: bool = True,
    single_note: Optional[str] = None,
    reset: bool = False,
    bridge: bool = False,
    continue_bridge: bool = False,
) -> PipelineResult:
    """
    Run the full GraphRAG indexing pipeline.
    Stages: load -> chunk -> extract -> build_graph -> community -> summarize -> embed
    """
    import sqlite3

    output = Path(output_dir)
    checkpoint_path = output / "checkpoint.json"
    db_path = str(output / "index.db")

    result = PipelineResult()

    # Normalize single_note to vault-relative path so it matches note.path
    if single_note:
        note_path = Path(single_note)
        vault = Path(vault_path)
        try:
            single_note = str(note_path.relative_to(vault)).replace("\\", "/")
        except ValueError:
            # Already relative or different root — normalize separators
            single_note = single_note.replace("\\", "/")

    # Reset if requested
    if reset and output.exists():
        shutil.rmtree(output)

    output.mkdir(parents=True, exist_ok=True)

    # Create or open database
    if not Path(db_path).exists():
        create_schema(db_path)

    # Load checkpoint
    completed = []
    if checkpoint_path.exists():
        checkpoint = json.loads(checkpoint_path.read_text())
        completed = checkpoint.get("completed_stages", [])

    # Initialize client if needed (skip in bridge mode)
    if llm_client is None and not bridge:
        gemini_key = os.environ.get("GEMINI_API_KEY")
        anthropic_key = os.environ.get("ANTHROPIC_API_KEY")
        if gemini_key:
            from gemini_client import GeminiClient
            llm_client = GeminiClient(api_key=gemini_key)
            print("Using Gemini Flash as LLM backend")
        elif anthropic_key:
            import anthropic
            llm_client = anthropic.Anthropic()
            print("Using Anthropic as LLM backend")
        else:
            raise PipelineError("Set GEMINI_API_KEY or ANTHROPIC_API_KEY")

    # Determine since timestamp for incremental
    since = 0.0
    if incremental and not reset and not single_note:
        conn = sqlite3.connect(db_path)
        row = conn.execute(
            "SELECT value FROM index_meta WHERE key = 'last_run'"
        ).fetchone()
        if row:
            since = float(row[0])
        conn.close()

    # Shared state between stages
    notes = []
    chunks = []
    entities = []
    relationships = []
    reindexed_note_paths = []  # tracks which notes are being reindexed for stale data pruning

    # --- Stage 1: Load ---
    if "load" not in completed:
        from loader import load_vault

        print("Stage 1/7: load", end="")
        notes = load_vault(vault_path, since=since)
        if single_note:
            notes = [n for n in notes if n.path == single_note or n.path.endswith("/" + single_note)]
        result.notes_processed = len(notes)
        reindexed_note_paths = [n.path for n in notes]
        print(f" — {len(notes)} notes loaded")

        completed.append("load")
        _save_checkpoint(checkpoint_path, completed)
    else:
        # Need to reload notes for subsequent stages
        from loader import load_vault
        notes = load_vault(vault_path, since=since)
        if single_note:
            notes = [n for n in notes if n.path == single_note or n.path.endswith("/" + single_note)]
        result.notes_processed = len(notes)
        reindexed_note_paths = [n.path for n in notes]

    # Detect deleted notes: paths in DB but no longer on disk
    deleted_paths = set()
    if incremental and not single_note:
        from loader import load_vault as _load_all
        all_current_paths = {n.path for n in _load_all(vault_path)}
        conn = sqlite3.connect(db_path)
        db_paths = {r[0] for r in conn.execute("SELECT DISTINCT note_path FROM chunks").fetchall()}
        deleted_paths = db_paths - all_current_paths
        if deleted_paths:
            print(f"Pruning {len(deleted_paths)} deleted note(s)")
            reindexed_note_paths.extend(deleted_paths)
            for dp in deleted_paths:
                # Get chunk IDs before deleting so we can clean embeddings
                chunk_ids = [r[0] for r in conn.execute(
                    "SELECT id FROM chunks WHERE note_path = ?", (dp,)
                ).fetchall()]
                conn.execute("DELETE FROM chunks WHERE note_path = ?", (dp,))
                for cid in chunk_ids:
                    try:
                        conn.execute("DELETE FROM chunk_embeddings WHERE chunk_id = ?", (cid,))
                    except Exception:
                        pass
                # Remove note from edge source_note lists; delete edge if no sources remain
                for edge_id, sn_raw in conn.execute("SELECT id, source_note FROM edges").fetchall():
                    if not sn_raw:
                        continue
                    try:
                        sn_list = json.loads(sn_raw)
                    except (json.JSONDecodeError, TypeError):
                        sn_list = [sn_raw] if sn_raw else []
                    if dp in sn_list:
                        remaining = [p for p in sn_list if p != dp]
                        if not remaining:
                            conn.execute("DELETE FROM edges WHERE id = ?", (edge_id,))
                        else:
                            conn.execute("UPDATE edges SET source_note = ? WHERE id = ?",
                                         (json.dumps(remaining), edge_id))
            conn.commit()
        conn.close()

    if not notes and not deleted_paths and incremental:
        print("No new or modified notes found. Index is up to date.")
        result.success = True
        result.stages_completed = completed
        return result

    # --- Stage 2: Chunk ---
    if "chunk" not in completed:
        from chunker import chunk_notes

        print("Stage 2/7: chunk", end="")
        chunks = chunk_notes(notes)
        print(f" — {len(chunks)} chunks created")

        completed.append("chunk")
        _save_checkpoint(checkpoint_path, completed)
    else:
        from chunker import chunk_notes
        chunks = chunk_notes(notes)

    # --- Stage 2.5: Prune stale chunks for reindexed notes ---
    if reindexed_note_paths:
        conn = sqlite3.connect(db_path)
        current_chunk_ids = {c.id for c in chunks}
        for note_path in reindexed_note_paths:
            old_rows = conn.execute(
                "SELECT id FROM chunks WHERE note_path = ?", (note_path,)
            ).fetchall()
            stale_ids = [r[0] for r in old_rows if r[0] not in current_chunk_ids]
            for stale_id in stale_ids:
                conn.execute("DELETE FROM chunks WHERE id = ?", (stale_id,))
                try:
                    conn.execute(
                        "DELETE FROM chunk_embeddings WHERE chunk_id = ?", (stale_id,)
                    )
                except Exception:
                    pass  # vec0 table may not exist yet
        conn.commit()
        conn.close()

    # --- Stage 3: Extract ---
    if "extract" not in completed:
        from extractor import Entity, Relationship, extract_from_chunk, EXTRACTION_PROMPT, _parse_response

        if bridge and not continue_bridge:
            # BRIDGE EXPORT: build prompts for chunks that need extraction
            print("Stage 3/7: extract (bridge — exporting prompts)")
            prompts = []
            for chunk in chunks:
                # Idempotent check — skip unchanged chunks
                conn = sqlite3.connect(db_path)
                existing = conn.execute(
                    "SELECT text FROM chunks WHERE id = ?", (chunk.id,)
                ).fetchone()
                conn.close()
                if existing and existing[0] == chunk.text:
                    # Reload cached extraction for graph building
                    _reload_cached_extraction(chunk.id, db_path, entities, relationships, Entity, Relationship)
                    continue
                prompts.append({
                    "id": chunk.id,
                    "stage": "extract",
                    "prompt": EXTRACTION_PROMPT.format(text=chunk.text),
                    "note_path": chunk.note_path,
                    "text": chunk.text,
                    "position": chunk.position,
                })

            if prompts:
                _write_bridge_prompts(output, prompts)
                _save_checkpoint(checkpoint_path, completed, bridge_stage="extract")
                print(f"  Exported {len(prompts)} prompts to bridge/prompts.json")
                raise BridgeHandoffRequired("extract")
            else:
                # All chunks cached, no LLM needed
                result.entities_created = len(entities)
                completed.append("extract")
                _save_checkpoint(checkpoint_path, completed)

        elif bridge and continue_bridge:
            # BRIDGE INGEST: read responses and process
            print("Stage 3/7: extract (bridge — ingesting responses)")
            responses = _read_bridge_responses(output)
            bridge_prompts = _read_bridge_prompts(output)
            prompt_meta = {p["id"]: p for p in bridge_prompts}

            for chunk in chunks:
                if chunk.id in responses:
                    ents, rels = _parse_response(responses[chunk.id], chunk.id)
                    entities.extend(ents)
                    relationships.extend(rels)

                    entity_ids = json.dumps([e.name for e in ents])
                    extraction_data = json.dumps({
                        "entities": [
                            {"name": e.name, "type": e.type, "description": e.description, "source_chunk_id": e.source_chunk_id}
                            for e in ents
                        ],
                        "relationships": [
                            {"source_name": r.source_name, "target_name": r.target_name, "description": r.description, "source_chunk_id": r.source_chunk_id}
                            for r in rels
                        ],
                    })
                    meta = prompt_meta.get(chunk.id, {})
                    conn = sqlite3.connect(db_path)
                    conn.execute(
                        "INSERT OR REPLACE INTO chunks (id, note_path, note_title, text, position, entity_ids, extraction_json) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?)",
                        (chunk.id, meta.get("note_path", chunk.note_path), "",
                         meta.get("text", chunk.text), meta.get("position", chunk.position),
                         entity_ids, extraction_data),
                    )
                    conn.commit()
                    conn.close()
                else:
                    _reload_cached_extraction(chunk.id, db_path, entities, relationships, Entity, Relationship)

            result.entities_created = len(entities)
            print(f" — {len(entities)} entities, {len(relationships)} relationships")
            completed.append("extract")
            _save_checkpoint(checkpoint_path, completed)
            # Reset so stage 6 can export fresh
            continue_bridge = False

        else:
            # Non-bridge: original behavior
            print("Stage 3/7: extract", end="")
            for chunk in chunks:
                ents, rels = extract_from_chunk(chunk, llm_client, db_path=db_path)

                if ents or rels:
                    entities.extend(ents)
                    relationships.extend(rels)

                    entity_ids = json.dumps([e.name for e in ents])
                    extraction_data = json.dumps({
                        "entities": [
                            {"name": e.name, "type": e.type, "description": e.description, "source_chunk_id": e.source_chunk_id}
                            for e in ents
                        ],
                        "relationships": [
                            {"source_name": r.source_name, "target_name": r.target_name, "description": r.description, "source_chunk_id": r.source_chunk_id}
                            for r in rels
                        ],
                    })
                    conn = sqlite3.connect(db_path)
                    conn.execute(
                        "INSERT OR REPLACE INTO chunks (id, note_path, note_title, text, position, entity_ids, extraction_json) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?)",
                        (chunk.id, chunk.note_path, "", chunk.text, chunk.position, entity_ids, extraction_data),
                    )
                    conn.commit()
                    conn.close()
                else:
                    # Chunk extracted to nothing — clear stale extraction
                    conn = sqlite3.connect(db_path)
                    conn.execute(
                        "INSERT OR REPLACE INTO chunks (id, note_path, note_title, text, position, entity_ids, extraction_json) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?)",
                        (chunk.id, chunk.note_path, "", chunk.text, chunk.position,
                         "[]", json.dumps({"entities": [], "relationships": []})),
                    )
                    conn.commit()
                    conn.close()

            result.entities_created = len(entities)
            print(f" — {len(entities)} entities, {len(relationships)} relationships")

            completed.append("extract")
            _save_checkpoint(checkpoint_path, completed)
    else:
        # Reload extraction data from DB for graph building
        from extractor import Entity, Relationship

        conn = sqlite3.connect(db_path)
        rows = conn.execute("SELECT extraction_json FROM chunks WHERE extraction_json IS NOT NULL").fetchall()
        conn.close()
        for (raw,) in rows:
            data = json.loads(raw)
            for e in data.get("entities", []):
                entities.append(Entity(
                    name=e["name"], type=e["type"],
                    description=e["description"], source_chunk_id=e["source_chunk_id"],
                ))
            for r in data.get("relationships", []):
                relationships.append(Relationship(
                    source_name=r["source_name"], target_name=r["target_name"],
                    description=r["description"], source_chunk_id=r["source_chunk_id"],
                ))
        result.entities_created = len(entities)

    # --- Stage 4: Build Graph ---
    if "build_graph" not in completed:
        from graph_builder import build_graph
        from loader import load_vault

        print("Stage 4/7: build_graph", end="")
        all_notes = load_vault(vault_path)
        build_graph(entities, relationships, all_notes, db_path, llm_client,
                    reindexed_note_paths=reindexed_note_paths)

        conn = sqlite3.connect(db_path)
        node_count = conn.execute("SELECT COUNT(*) FROM nodes").fetchone()[0]
        edge_count = conn.execute("SELECT COUNT(*) FROM edges").fetchone()[0]
        conn.close()
        print(f" — {node_count} nodes, {edge_count} edges")

        completed.append("build_graph")
        _save_checkpoint(checkpoint_path, completed)

    # --- Stage 5: Community Detection ---
    if "community" not in completed:
        from community import detect_communities

        print("Stage 5/7: community", end="")
        detect_communities(db_path)

        conn = sqlite3.connect(db_path)
        comm_count = conn.execute("SELECT COUNT(*) FROM communities").fetchone()[0]
        conn.close()
        result.communities_created = comm_count
        print(f" — {comm_count} communities detected")

        completed.append("community")
        _save_checkpoint(checkpoint_path, completed)

    # --- Stage 6: Summarize ---
    if "summarize" not in completed:
        from summarizer import summarize_all_communities, build_leaf_prompt, build_parent_prompt

        if bridge and not continue_bridge:
            # BRIDGE EXPORT: build summarization prompts
            print("Stage 6/7: summarize (bridge — exporting prompts)")
            conn = sqlite3.connect(db_path)
            prompts = []
            # Level 2 (leaf): use leaf prompt
            communities_l2 = conn.execute(
                "SELECT id FROM communities WHERE level = 2 AND (summary IS NULL OR summary = '')",
            ).fetchall()
            for (comm_id,) in communities_l2:
                prompt_text = build_leaf_prompt(conn, comm_id)
                if prompt_text:
                    prompts.append({
                        "id": comm_id,
                        "stage": "summarize",
                        "prompt": prompt_text,
                    })

            # Levels 1 and 0 (parent): use parent prompt if child summaries exist
            for level in [1, 0]:
                communities = conn.execute(
                    "SELECT id FROM communities WHERE level = ? AND (summary IS NULL OR summary = '')",
                    (level,),
                ).fetchall()
                for (comm_id,) in communities:
                    prompt_text = build_parent_prompt(conn, comm_id)
                    if prompt_text:
                        prompts.append({
                            "id": comm_id,
                            "stage": "summarize",
                            "prompt": prompt_text,
                        })
                    else:
                        # Fallback to leaf prompt if no child summaries yet
                        prompt_text = build_leaf_prompt(conn, comm_id)
                        if prompt_text:
                            prompts.append({
                                "id": comm_id,
                                "stage": "summarize",
                                "prompt": prompt_text,
                            })
            conn.close()

            if prompts:
                _write_bridge_prompts(output, prompts)
                _save_checkpoint(checkpoint_path, completed, bridge_stage="summarize")
                print(f"  Exported {len(prompts)} prompts to bridge/prompts.json")
                raise BridgeHandoffRequired("summarize")
            else:
                completed.append("summarize")
                _save_checkpoint(checkpoint_path, completed)

        elif bridge and continue_bridge:
            # BRIDGE INGEST: read responses and store summaries
            print("Stage 6/7: summarize (bridge — ingesting responses)")
            responses = _read_bridge_responses(output)
            conn = sqlite3.connect(db_path)
            for comm_id, summary in responses.items():
                token_count = len(summary.split())
                conn.execute(
                    "UPDATE communities SET summary = ?, token_count = ? WHERE id = ?",
                    (summary, token_count, comm_id),
                )
            conn.commit()
            conn.close()
            print(f" — {len(responses)} communities summarized")
            completed.append("summarize")
            _save_checkpoint(checkpoint_path, completed)
            continue_bridge = False

        else:
            # Non-bridge: original behavior
            print("Stage 6/7: summarize", end="")
            summarize_all_communities(db_path, llm_client)
            print(" — done")

            completed.append("summarize")
            _save_checkpoint(checkpoint_path, completed)

    # --- Stage 7: Embed ---
    if "embed" not in completed:
        from embedder import embed_all

        print("Stage 7/7: embed", end="")
        embed_all(db_path)
        print(" — done")

        completed.append("embed")
        _save_checkpoint(checkpoint_path, completed)

    # Write metadata
    conn = sqlite3.connect(db_path)
    conn.execute(
        "INSERT OR REPLACE INTO index_meta (key, value) VALUES ('last_run', ?)",
        (str(time.time()),),
    )
    conn.execute(
        "INSERT OR REPLACE INTO index_meta (key, value) VALUES ('vault_path', ?)",
        (vault_path,),
    )
    note_count = conn.execute("SELECT COUNT(DISTINCT note_path) FROM chunks").fetchone()[0]
    conn.execute(
        "INSERT OR REPLACE INTO index_meta (key, value) VALUES ('note_count', ?)",
        (str(note_count),),
    )
    entity_count = conn.execute("SELECT COUNT(*) FROM nodes").fetchone()[0]
    conn.execute(
        "INSERT OR REPLACE INTO index_meta (key, value) VALUES ('entity_count', ?)",
        (str(entity_count),),
    )
    comm_count = conn.execute("SELECT COUNT(*) FROM communities").fetchone()[0]
    conn.execute(
        "INSERT OR REPLACE INTO index_meta (key, value) VALUES ('community_count', ?)",
        (str(comm_count),),
    )
    conn.commit()
    conn.close()

    # Clean up checkpoint and bridge files on success
    if checkpoint_path.exists():
        checkpoint_path.unlink()
    if bridge:
        _cleanup_bridge(output)

    result.success = True
    result.stages_completed = completed
    return result


def _save_checkpoint(path: Path, completed: list, bridge_stage: str = None) -> None:
    data = {"completed_stages": completed, "timestamp": time.time()}
    if bridge_stage:
        data["bridge_stage"] = bridge_stage
    path.write_text(json.dumps(data))


def _write_bridge_prompts(output_dir: Path, prompts: list) -> Path:
    """Write prompts to bridge/prompts.json."""
    bridge_dir = output_dir / "bridge"
    bridge_dir.mkdir(exist_ok=True)
    path = bridge_dir / "prompts.json"
    path.write_text(json.dumps(prompts, indent=2))
    return path


def _read_bridge_prompts(output_dir: Path) -> list:
    """Read bridge/prompts.json as a list."""
    path = output_dir / "bridge" / "prompts.json"
    return json.loads(path.read_text())


def _read_bridge_responses(output_dir: Path) -> dict:
    """Read bridge/responses.json. Returns dict of id -> response text."""
    path = output_dir / "bridge" / "responses.json"
    data = json.loads(path.read_text())
    return {item["id"]: item["response"] for item in data}


def _cleanup_bridge(output_dir: Path):
    """Remove bridge directory on successful completion."""
    bridge_dir = output_dir / "bridge"
    if bridge_dir.exists():
        shutil.rmtree(bridge_dir)


def _reload_cached_extraction(chunk_id, db_path, entities, relationships, Entity, Relationship):
    """Reload cached extraction data from DB for unchanged chunks."""
    import sqlite3
    conn = sqlite3.connect(db_path)
    row = conn.execute(
        "SELECT extraction_json FROM chunks WHERE id = ?", (chunk_id,)
    ).fetchone()
    conn.close()
    if row and row[0] and row[0] != "{}":
        data = json.loads(row[0])
        for e in data.get("entities", []):
            entities.append(Entity(
                name=e["name"], type=e["type"],
                description=e["description"], source_chunk_id=e["source_chunk_id"],
            ))
        for r in data.get("relationships", []):
            relationships.append(Relationship(
                source_name=r["source_name"], target_name=r["target_name"],
                description=r["description"], source_chunk_id=r["source_chunk_id"],
            ))


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="GraphRAG indexing pipeline")
    parser.add_argument("--vault", required=True, help="Path to vault directory")
    parser.add_argument("--output", required=True, help="Output directory for .graphrag")
    parser.add_argument("--no-incremental", action="store_true", help="Full reindex")
    parser.add_argument("--note", help="Index a single note only")
    parser.add_argument("--reset", action="store_true", help="Delete and rebuild index")
    parser.add_argument("--bridge", action="store_true", help="Bridge mode: export prompts for Claude Code")
    parser.add_argument("--continue", dest="continue_bridge", action="store_true", help="Resume after bridge prompts processed")

    args = parser.parse_args()

    try:
        result = run_pipeline(
            vault_path=args.vault,
            output_dir=args.output,
            incremental=not args.no_incremental,
            single_note=args.note,
            reset=args.reset,
            bridge=args.bridge,
            continue_bridge=args.continue_bridge,
        )

        if result.success:
            print(f"\nIndexed {result.notes_processed} notes -> "
                  f"{result.entities_created} entities -> "
                  f"{result.communities_created} communities")
        else:
            print("\nPipeline failed.")
    except BridgeHandoffRequired:
        sys.exit(BRIDGE_EXIT_CODE)
    except PipelineError as e:
        print(f"ERROR: {e}")
        sys.exit(1)
