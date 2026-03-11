"""Shared test helpers and constants."""

from pathlib import Path
from unittest.mock import MagicMock

FIXTURES_DIR = Path(__file__).parent / "fixtures"
VAULT_DIR = FIXTURES_DIR / "vault"
FIXTURE_DB = FIXTURES_DIR / "index.db"
LLM_RESPONSES_DIR = FIXTURES_DIR / "llm_responses"


def make_mock_response(text: str):
    """Helper to create a mocked LLM response with specific text."""
    client = MagicMock()
    client.messages.create.return_value = MagicMock(
        content=[MagicMock(text=text)]
    )
    return client


def make_note(body: str, title: str = "Test Note", links: list = None):
    """Create a test Note without reading a file."""
    from loader import Note
    return Note(
        id="test-id-001",
        path="test-note.md",
        title=title,
        body=body,
        frontmatter={},
        outgoing_links=links or [],
        mtime=1700000000.0,
    )


def make_chunk(text: str, note_id: str = "test-id-001"):
    """Create a test TextUnit."""
    from chunker import TextUnit
    return TextUnit(
        id="chunk-001",
        note_id=note_id,
        note_path="test-note.md",
        text=text,
        position=0,
        token_count=len(text.split()),
    )
