import pytest

from chunker import chunk_notes
from helpers import make_note


def test_small_note_produces_single_chunk():
    note = make_note("Short content that is well under the limit.")
    chunks = chunk_notes([note])
    assert len(chunks) == 1
    assert chunks[0].note_id == note.id
    assert chunks[0].position == 0


def test_large_note_produces_multiple_chunks():
    large_body = " ".join(["word"] * 1200)
    note = make_note(large_body)
    chunks = chunk_notes([note], max_tokens=800)
    assert len(chunks) == 2


def test_chunks_respect_max_token_limit():
    large_body = " ".join(["word"] * 2400)
    note = make_note(large_body)
    chunks = chunk_notes([note], max_tokens=800)
    assert all(c.token_count <= 800 for c in chunks)


def test_chunks_have_overlap():
    # Use simple repeated word so tokenizer maps 1:1 with words
    large_body = " ".join(["word"] * 1200)
    note = make_note(large_body)
    chunks = chunk_notes([note], max_tokens=800, overlap=100)
    assert len(chunks) >= 2
    # The second chunk should start before where the first chunk ends (token-wise)
    # Since both chunks contain the same word, verify the total token coverage
    # exceeds the note length minus overlap
    total_tokens = sum(c.token_count for c in chunks)
    assert total_tokens > 1200  # overlap means tokens are counted twice


def test_chunk_ids_are_unique():
    from loader import Note
    note_a = Note(id="id-aaa", path="note-a.md", title="Note A",
                  body="Content A", frontmatter={}, outgoing_links=[], mtime=0)
    note_b = Note(id="id-bbb", path="note-b.md", title="Note B",
                  body="Content B", frontmatter={}, outgoing_links=[], mtime=0)
    chunks = chunk_notes([note_a, note_b])
    ids = [c.id for c in chunks]
    assert len(ids) == len(set(ids))


def test_multiple_notes_produce_separate_chunks():
    notes = [make_note(f"Content of note {i}") for i in range(5)]
    chunks = chunk_notes(notes)
    assert len(chunks) == 5
