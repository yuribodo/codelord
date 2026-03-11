"""Stage 1: Load vault notes from markdown files."""

import hashlib
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import List


@dataclass
class Note:
    id: str
    path: str
    title: str
    body: str
    frontmatter: dict
    outgoing_links: List[str] = field(default_factory=list)
    mtime: float = 0.0


_WIKI_LINK_RE = re.compile(r"\[\[([^\]]+)\]\]")
_FRONTMATTER_RE = re.compile(r"^---\s*\r?\n(.*?)\r?\n---\s*(?:\r?\n|$)", re.DOTALL)
_H1_RE = re.compile(r"^#\s+(.+)$", re.MULTILINE)


def _parse_frontmatter(text: str) -> tuple:
    """Return (frontmatter_dict, body_without_frontmatter)."""
    text = text.replace("\r\n", "\n")
    match = _FRONTMATTER_RE.match(text)
    if not match:
        return {}, text

    import yaml

    try:
        fm = yaml.safe_load(match.group(1)) or {}
    except Exception:
        fm = {}

    body = text[match.end():]
    return fm, body


def _extract_title(body: str, filename: str) -> str:
    """Extract title from first H1, fallback to filename."""
    match = _H1_RE.search(body)
    if match:
        return match.group(1).strip()
    return Path(filename).stem


def _extract_wiki_links(text: str) -> List[str]:
    """Extract all [[wiki-link]] targets."""
    return _WIKI_LINK_RE.findall(text)


def _note_id(path: str) -> str:
    """Generate deterministic ID from path."""
    return hashlib.sha256(path.encode()).hexdigest()[:8]


def load_vault(vault_path: str, since: float = 0.0) -> List[Note]:
    """
    Read all .md files from vault.
    If since > 0, return only notes modified after that timestamp (incremental).
    Skips .graphrag/ directory and non-.md files.
    """
    vault = Path(vault_path)
    notes = []

    for md_file in vault.rglob("*.md"):
        # Skip .graphrag directory
        rel = md_file.relative_to(vault)
        if rel.parts[0] == ".graphrag":
            continue

        mtime = md_file.stat().st_mtime
        if since > 0 and mtime <= since:
            continue

        text = md_file.read_text(encoding="utf-8")
        frontmatter, body = _parse_frontmatter(text)
        rel_path = str(rel).replace("\\", "/")

        notes.append(Note(
            id=_note_id(rel_path),
            path=rel_path,
            title=_extract_title(body, md_file.name),
            body=body,
            frontmatter=frontmatter,
            outgoing_links=_extract_wiki_links(text),
            mtime=mtime,
        ))

    return notes
