import time
from pathlib import Path

import pytest

from loader import load_vault


def test_load_vault_finds_all_markdown_files(vault_path):
    notes = load_vault(vault_path)
    assert len(notes) == 15


def test_load_vault_parses_title_from_h1(vault_path):
    notes = load_vault(vault_path)
    auth_note = next(n for n in notes if "auth-jwt" in n.path)
    assert auth_note.title == "JWT Authentication Pattern"


def test_load_vault_extracts_wiki_links(vault_path):
    notes = load_vault(vault_path)
    auth_note = next(n for n in notes if "auth-jwt" in n.path)
    assert "rate-limiting" in auth_note.outgoing_links
    assert "session-management" in auth_note.outgoing_links
    assert "api-design" in auth_note.outgoing_links


def test_load_vault_parses_frontmatter(vault_path):
    notes = load_vault(vault_path)
    auth_note = next(n for n in notes if "auth-jwt" in n.path)
    assert "security" in auth_note.frontmatter.get("tags", [])


def test_load_vault_incremental_returns_only_modified(temp_vault):
    notes_all = load_vault(temp_vault, since=0)
    assert len(notes_all) == 15

    note_path = Path(temp_vault) / "auth-jwt.md"
    recent_mtime = time.time() - 1
    time.sleep(0.1)
    note_path.write_text(note_path.read_text() + "\n\nEdited.")

    notes_incremental = load_vault(temp_vault, since=recent_mtime)
    assert len(notes_incremental) == 1
    assert "auth-jwt" in notes_incremental[0].path


def test_load_vault_ignores_non_markdown_files(temp_vault):
    (Path(temp_vault) / "config.json").write_text('{"key": "value"}')
    (Path(temp_vault) / "image.png").write_bytes(b"fake image")

    notes = load_vault(temp_vault)
    assert len(notes) == 15
