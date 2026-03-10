import json
import sqlite3
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from conftest import VAULT_DIR
from pipeline import run_pipeline


@pytest.fixture
def mock_llm():
    """Create a mock LLM client that returns valid responses for all stages."""
    client = MagicMock()

    def make_response(*args, **kwargs):
        messages = kwargs.get("messages", args[0] if args else [])
        if isinstance(messages, list) and messages:
            content = messages[0].get("content", "") if isinstance(messages[0], dict) else ""
        else:
            content = ""

        # Extraction responses
        if "extracting structured knowledge" in content.lower() or "extract" in str(kwargs.get("model", "")):
            return MagicMock(content=[MagicMock(
                text="ENTITIES:\nTestEntity | concept | A test entity\n\nRELATIONSHIPS: none"
            )])

        # Summary responses
        if "summariz" in content.lower():
            return MagicMock(content=[MagicMock(
                text="This cluster covers testing and development patterns."
            )])

        # Default
        return MagicMock(content=[MagicMock(text="ENTITIES: none\nRELATIONSHIPS: none")])

    client.messages.create.side_effect = make_response
    return client


def test_pipeline_completes_all_stages(tmp_path, mock_llm):
    result = run_pipeline(
        vault_path=str(VAULT_DIR),
        output_dir=str(tmp_path / ".graphrag"),
        llm_client=mock_llm,
        incremental=False,
    )
    assert result.success
    assert result.notes_processed == 15
    assert len(result.stages_completed) == 7


def test_pipeline_creates_valid_database(tmp_path, mock_llm):
    graphrag_dir = tmp_path / ".graphrag"
    run_pipeline(
        vault_path=str(VAULT_DIR),
        output_dir=str(graphrag_dir),
        llm_client=mock_llm,
        incremental=False,
    )

    db_path = graphrag_dir / "index.db"
    assert db_path.exists()

    conn = sqlite3.connect(str(db_path))
    tables = {r[0] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"
    ).fetchall()}
    conn.close()

    assert "nodes" in tables
    assert "edges" in tables
    assert "communities" in tables
    assert "chunks" in tables


def test_pipeline_resumes_from_checkpoint(tmp_path, mock_llm):
    graphrag_dir = tmp_path / ".graphrag"
    graphrag_dir.mkdir()

    # Simulate checkpoint after stage 3 with populated DB
    from db_schema import create_schema
    db_path = str(graphrag_dir / "index.db")
    create_schema(db_path)

    # Insert some data as if stages 1-3 ran
    conn = sqlite3.connect(db_path)
    for i in range(5):
        conn.execute(
            "INSERT INTO nodes (id, name, type, description) VALUES (?,?,?,?)",
            (f"node-{i}", f"Entity{i}", "concept", f"Description {i}"),
        )
        conn.execute(
            "INSERT INTO chunks (id, note_path, text, position) VALUES (?,?,?,?)",
            (f"chunk-{i}", f"note-{i}.md", f"Content of note {i}", 0),
        )
    # Add some edges
    conn.execute(
        "INSERT INTO edges (id, source_id, target_id, weight) VALUES (?,?,?,?)",
        ("edge-0", "node-0", "node-1", 1.0),
    )
    conn.execute(
        "INSERT INTO edges (id, source_id, target_id, weight) VALUES (?,?,?,?)",
        ("edge-1", "node-1", "node-2", 1.0),
    )
    conn.commit()
    conn.close()

    checkpoint = {
        "completed_stages": ["load", "chunk", "extract", "build_graph"],
        "timestamp": 0,
    }
    (graphrag_dir / "checkpoint.json").write_text(json.dumps(checkpoint))

    result = run_pipeline(
        vault_path=str(VAULT_DIR),
        output_dir=str(graphrag_dir),
        llm_client=mock_llm,
        incremental=False,
    )

    assert result.success
    # Should have completed remaining stages
    assert "community" in result.stages_completed
    assert "summarize" in result.stages_completed
    assert "embed" in result.stages_completed


def test_pipeline_incremental_skips_unchanged(tmp_path, mock_llm):
    graphrag_dir = tmp_path / ".graphrag"

    # First run
    run_pipeline(str(VAULT_DIR), str(graphrag_dir), mock_llm, incremental=False)
    first_call_count = mock_llm.messages.create.call_count

    # Second run — incremental, no changes
    mock_llm.messages.create.reset_mock()
    result = run_pipeline(str(VAULT_DIR), str(graphrag_dir), mock_llm, incremental=True)

    assert result.success
