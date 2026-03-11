"""Stage 3: Extract entities and relationships from text chunks via LLM."""

import sqlite3
import time
from dataclasses import dataclass
from typing import List, Optional, Tuple

from chunker import TextUnit


@dataclass
class Entity:
    name: str
    type: str
    description: str
    source_chunk_id: str


@dataclass
class Relationship:
    source_name: str
    target_name: str
    description: str
    source_chunk_id: str


EXTRACTION_PROMPT = """You are extracting structured knowledge from a software developer's note.

Note content:
{text}

Extract:
1. ENTITIES — things with independent meaning in a developer's knowledge base.
   Format one per line: NAME | TYPE | one-sentence description
   Valid types: pattern | decision | technology | concept | project | person
   Rules: only extract what's explicitly present, be specific, no generic terms like "code" or "file"

2. RELATIONSHIPS — connections between the entities you found above.
   Format one per line: SOURCE_NAME | VERB_PHRASE | TARGET_NAME | one-sentence description

Return ONLY the structured data. Start with "ENTITIES:" then "RELATIONSHIPS:".
If none found, write "ENTITIES: none" or "RELATIONSHIPS: none"."""

VALID_TYPES = {"pattern", "decision", "technology", "concept", "project", "person"}


def _parse_response(
    text: str, chunk_id: str
) -> Tuple[List[Entity], List[Relationship]]:
    """Parse pipe-delimited LLM response into entities and relationships."""
    entities = []
    relationships = []

    lines = text.strip().split("\n")
    section = None

    for line in lines:
        line = line.strip()
        if not line:
            continue

        if line.upper().startswith("ENTITIES:"):
            section = "entities"
            rest = line[len("ENTITIES:"):].strip()
            if rest.lower() == "none":
                section = None
            continue
        elif line.upper().startswith("RELATIONSHIPS:"):
            section = "relationships"
            rest = line[len("RELATIONSHIPS:"):].strip()
            if rest.lower() == "none":
                section = None
            continue

        if section == "entities":
            parts = [p.strip() for p in line.split("|")]
            if len(parts) >= 3:
                entity_type = parts[1].lower()
                if entity_type not in VALID_TYPES:
                    entity_type = "concept"
                entities.append(Entity(
                    name=parts[0],
                    type=entity_type,
                    description=parts[2],
                    source_chunk_id=chunk_id,
                ))
        elif section == "relationships":
            parts = [p.strip() for p in line.split("|")]
            if len(parts) >= 4:
                relationships.append(Relationship(
                    source_name=parts[0],
                    target_name=parts[2],
                    description=parts[3],
                    source_chunk_id=chunk_id,
                ))

    return entities, relationships


def extract_from_chunk(
    chunk: TextUnit,
    client,
    db_path: Optional[str] = None,
    max_retries: int = 3,
) -> Tuple[List[Entity], List[Relationship]]:
    """
    Extract entities and relationships from a text chunk via Claude Haiku.
    Idempotent: skips if chunk.id already in chunks table.
    Retries with exponential backoff on API errors.
    """
    # Idempotent check — re-extract if content changed
    if db_path:
        conn = sqlite3.connect(db_path)
        existing = conn.execute(
            "SELECT text FROM chunks WHERE id = ?", (chunk.id,)
        ).fetchone()
        conn.close()
        if existing:
            if existing[0] == chunk.text:
                return [], []
            # Content changed — delete old row so extraction proceeds
            conn = sqlite3.connect(db_path)
            conn.execute("DELETE FROM chunks WHERE id = ?", (chunk.id,))
            conn.commit()
            conn.close()

    prompt = EXTRACTION_PROMPT.format(text=chunk.text)

    last_error = None
    for attempt in range(max_retries):
        try:
            response = client.messages.create(
                model="claude-haiku-4-5-20241022",
                max_tokens=2000,
                messages=[{"role": "user", "content": prompt}],
            )
            text = response.content[0].text
            return _parse_response(text, chunk.id)
        except Exception as e:
            last_error = e
            if attempt < max_retries - 1:
                time.sleep(2**attempt)

    raise last_error
