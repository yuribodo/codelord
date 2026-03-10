import pytest
import shutil
import sys
from pathlib import Path
from unittest.mock import MagicMock

# Add parent directory to path so we can import modules
sys.path.insert(0, str(Path(__file__).parent.parent))
# Add tests directory to path so helpers.py is importable
sys.path.insert(0, str(Path(__file__).parent))

from helpers import VAULT_DIR, FIXTURE_DB, LLM_RESPONSES_DIR


# -- Vault fixtures --

@pytest.fixture
def vault_path():
    """Return the path to the fixture vault (read-only)."""
    return str(VAULT_DIR)


@pytest.fixture
def temp_vault(tmp_path):
    """Copy the fixture vault to a temporary directory (read-write)."""
    dest = tmp_path / "vault"
    shutil.copytree(VAULT_DIR, dest)
    return str(dest)


@pytest.fixture
def temp_db(tmp_path):
    """Create a temporary SQLite DB with the correct schema."""
    from db_schema import create_schema
    db_path = str(tmp_path / "index.db")
    create_schema(db_path)
    return db_path


@pytest.fixture
def fixture_db(tmp_path):
    """Copy the fixture index.db to temp (for tests that need to modify)."""
    if not FIXTURE_DB.exists():
        pytest.skip("Fixture index.db not yet generated")
    dest = tmp_path / "index.db"
    shutil.copy(FIXTURE_DB, dest)
    return str(dest)


# -- LLM mock fixtures --

@pytest.fixture
def mock_claude():
    """Mocked Anthropic client. Returns empty extraction by default."""
    client = MagicMock()
    client.messages.create.return_value = MagicMock(
        content=[MagicMock(text="ENTITIES: none\nRELATIONSHIPS: none")]
    )
    return client


@pytest.fixture
def mock_claude_with_responses():
    """Mocked Anthropic client with recorded responses from llm_responses/."""
    if not LLM_RESPONSES_DIR.exists():
        client = MagicMock()

        def make_response(*args, **kwargs):
            return MagicMock(
                content=[MagicMock(text="ENTITIES: none\nRELATIONSHIPS: none")]
            )

        client.messages.create.side_effect = make_response
        return client

    responses = sorted(LLM_RESPONSES_DIR.glob("*.txt"))
    texts = [r.read_text() for r in responses]

    client = MagicMock()
    client.messages.create.side_effect = [
        MagicMock(content=[MagicMock(text=t)]) for t in texts
    ]
    return client
