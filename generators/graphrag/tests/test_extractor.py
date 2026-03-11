import pytest
from unittest.mock import MagicMock

from helpers import make_chunk, make_mock_response
from extractor import extract_from_chunk


VALID_EXTRACTION = """
ENTITIES:
JWT | technology | JSON Web Token for stateless authentication
Redis | technology | In-memory data store for caching
RS256 | technology | Asymmetric signing algorithm for JWT

RELATIONSHIPS:
JWT | signed_with | RS256 | JWT tokens must be signed using RS256 algorithm
JWT | cached_in | Redis | Validated JWT tokens are cached in Redis
"""

EMPTY_EXTRACTION = """
ENTITIES: none
RELATIONSHIPS: none
"""

PARTIAL_EXTRACTION = """
ENTITIES:
PostgreSQL | technology | Relational database for persistent storage

RELATIONSHIPS: none
"""

MALFORMED_EXTRACTION = """
This is some random text that doesn't follow the format at all.
JWT is mentioned here but not structured.
"""


def test_extractor_parses_entities_correctly():
    client = make_mock_response(VALID_EXTRACTION)
    chunk = make_chunk("JWT signed with RS256, cached in Redis.")
    entities, rels = extract_from_chunk(chunk, client)
    assert len(entities) == 3
    names = {e.name for e in entities}
    assert "JWT" in names
    assert "Redis" in names
    assert "RS256" in names


def test_extractor_parses_entity_types():
    client = make_mock_response(VALID_EXTRACTION)
    entities, _ = extract_from_chunk(make_chunk("text"), client)
    for entity in entities:
        assert entity.type in ["pattern", "decision", "technology",
                                "concept", "project", "person"]


def test_extractor_parses_relationships_correctly():
    client = make_mock_response(VALID_EXTRACTION)
    _, rels = extract_from_chunk(make_chunk("text"), client)
    assert len(rels) == 2
    assert any(r.source_name == "JWT" and r.target_name == "RS256" for r in rels)
    assert any(r.source_name == "JWT" and r.target_name == "Redis" for r in rels)


def test_extractor_handles_empty_response():
    client = make_mock_response(EMPTY_EXTRACTION)
    entities, rels = extract_from_chunk(make_chunk("boring text"), client)
    assert entities == []
    assert rels == []


def test_extractor_handles_entities_only():
    client = make_mock_response(PARTIAL_EXTRACTION)
    entities, rels = extract_from_chunk(make_chunk("postgres text"), client)
    assert len(entities) == 1
    assert entities[0].name == "PostgreSQL"
    assert rels == []


def test_extractor_handles_malformed_response_gracefully():
    client = make_mock_response(MALFORMED_EXTRACTION)
    entities, rels = extract_from_chunk(make_chunk("text"), client)
    assert isinstance(entities, list)
    assert isinstance(rels, list)


def test_extractor_attaches_chunk_id_to_entities():
    client = make_mock_response(VALID_EXTRACTION)
    chunk = make_chunk("text")
    entities, _ = extract_from_chunk(chunk, client)
    for entity in entities:
        assert entity.source_chunk_id == chunk.id


def test_extractor_retries_on_api_error():
    client = MagicMock()
    client.messages.create.side_effect = [
        Exception("rate limit"),
        Exception("rate limit"),
        MagicMock(content=[MagicMock(text=VALID_EXTRACTION)]),
    ]
    entities, _ = extract_from_chunk(make_chunk("text"), client)
    assert client.messages.create.call_count == 3
    assert len(entities) == 3


def test_extractor_raises_after_max_retries():
    client = MagicMock()
    client.messages.create.side_effect = Exception("persistent error")

    with pytest.raises(Exception):
        extract_from_chunk(make_chunk("text"), client)
    assert client.messages.create.call_count == 3


def test_extractor_skips_already_processed_chunk(temp_db):
    import sqlite3
    conn = sqlite3.connect(temp_db)
    conn.execute(
        "INSERT INTO chunks (id, note_path, note_title, text, position) "
        "VALUES ('chunk-001', 'test.md', 'Test', 'text', 0)"
    )
    conn.commit()
    conn.close()

    client = make_mock_response(VALID_EXTRACTION)
    chunk = make_chunk("text")
    extract_from_chunk(chunk, client, db_path=temp_db)
    client.messages.create.assert_not_called()
