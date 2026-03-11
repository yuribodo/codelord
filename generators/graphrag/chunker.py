"""Stage 2: Chunk notes into text units for extraction."""

import hashlib
from dataclasses import dataclass
from typing import List

import tiktoken

from loader import Note


@dataclass
class TextUnit:
    id: str
    note_id: str
    note_path: str
    text: str
    position: int
    token_count: int


_ENCODING = None


def _get_encoding():
    global _ENCODING
    if _ENCODING is None:
        _ENCODING = tiktoken.get_encoding("cl100k_base")
    return _ENCODING


def _chunk_id(note_id: str, position: int) -> str:
    return hashlib.sha256(f"{note_id}:{position}".encode()).hexdigest()[:12]


def chunk_notes(
    notes: List[Note], max_tokens: int = 800, overlap: int = 100
) -> List[TextUnit]:
    """
    Chunk notes into text units.
    Notes <= max_tokens: 1 chunk.
    Notes > max_tokens: sliding window with overlap.
    """
    if max_tokens <= 0:
        raise ValueError("max_tokens must be > 0")
    if overlap < 0 or overlap >= max_tokens:
        raise ValueError("overlap must be >= 0 and < max_tokens")

    enc = _get_encoding()
    chunks = []

    for note in notes:
        tokens = enc.encode(note.body)
        total = len(tokens)

        if total <= max_tokens:
            chunks.append(TextUnit(
                id=_chunk_id(note.id, 0),
                note_id=note.id,
                note_path=note.path,
                text=note.body,
                position=0,
                token_count=total,
            ))
        else:
            position = 0
            start = 0
            while start < total:
                end = min(start + max_tokens, total)
                chunk_tokens = tokens[start:end]
                text = enc.decode(chunk_tokens)

                chunks.append(TextUnit(
                    id=_chunk_id(note.id, position),
                    note_id=note.id,
                    note_path=note.path,
                    text=text,
                    position=position,
                    token_count=len(chunk_tokens),
                ))

                position += 1
                start += max_tokens - overlap
                if end == total:
                    break

    return chunks
