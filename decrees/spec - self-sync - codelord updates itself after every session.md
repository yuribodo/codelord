---
description: Auto-sync docs, specs, and vault notes after code changes, user teachings, and study sessions
created: 2026-03-09
status: active
---

# Self-Sync

Codelord should update its own knowledge after every meaningful interaction —
not just when the user remembers to invoke `/done` or `/remember`. Knowledge
earned in a session must survive to the next session without manual ceremony.

## Target

Three gaps exist today:

1. **Docs drift** — DOCS.md describes code from the session it was written in.
   After bug fixes or refactors, it silently becomes wrong. Nobody re-reads
   DOCS.md to check if it still matches.

2. **Passive knowledge loss** — when the user teaches something in a prompt
   ("on Windows the exe is python.exe", "always use INSERT OR IGNORE here"),
   that knowledge dies with the session unless the user explicitly says `/remember`.

3. **Study sessions evaporate** — when the user says "let's study X" or pastes
   documentation, the learning happens but nothing is persisted. Next session,
   the same ground gets re-covered.

## Behaviour

### Auto-capture triggers (no skill invocation needed)

- When the user asks to study, research, or learn about a topic, codelord
  researches it AND saves key findings to the vault — not one or the other
- When the user pastes external content (docs, articles, error explanations,
  stack traces with solutions), codelord extracts insights and writes them
  to vault notes without requiring `/document`
- When the user corrects codelord or teaches a fact in conversation ("actually
  you need to do X", "on Windows this works differently"), codelord captures
  the correction as a vault note with confirmation: "Captured: [claim]. Right?"
- When the user states a preference or rule ("always use bun", "never auto-commit",
  "I prefer X over Y"), codelord saves it to the vault's user-preferences or
  project conventions

### Detection heuristics

- **Study signal**: prompt contains "let's study", "learn about", "explain how",
  "how does X work", "teach me", "I want to understand"
- **Docs signal**: prompt contains a URL, a pasted code block with attribution,
  a markdown document, or text longer than 500 chars that reads like documentation
- **Correction signal**: prompt contains "actually", "no, you should", "that's wrong",
  "the correct way is", "on [platform] you need to", or follows a codelord mistake
- **Preference signal**: prompt contains "always", "never", "I prefer", "from now on",
  "use X instead of Y"

### Confirmation before write

- Auto-capture always confirms before writing: present the extracted claim(s) and
  ask "Save to vault?" — one-line confirmation, not a wall of text
- If the user says no, don't save and don't ask again for the same claim
- If the user says yes, write the note and report the path
- Exception: study sessions can batch multiple claims and confirm once at the end

### Docs sync (`/codelord:sync`)

- Compares `git diff --name-only` (or staged changes) against DOCS.md sections
- For each changed module that has a corresponding DOCS.md section, regenerates
  that section from the current source code
- Sections for unchanged modules are preserved verbatim
- If no DOCS.md exists, offers to create one from scratch
- Also checks decrees/: if a spec's Mapping files were modified, re-validates
  claims against the new code and flags drift

### Integration with `/codelord:done`

- `done` runs a lightweight sync check before closing the session:
  1. Lists changed files since session start
  2. If any file has a DOCS.md section → flag: "DOCS.md has stale sections for: X, Y. Run /codelord:sync?"
  3. If any insight was auto-captured during the session → summarize: "Captured N notes this session"
  4. If corrections were made but not yet captured → prompt: "You taught me X. Save to vault?"

### Where auto-captured notes go

- Study findings → `vault/notes/` as atomic notes (same as `/document` output)
- User corrections → `vault/notes/` as atomic notes with tag `source: user-correction`
- User preferences → `vault/self/preferences.md` (append, deduplicate)
- Project-specific conventions → project map's conventions section

## Verification

- Paste a documentation excerpt in a prompt → codelord extracts claims and asks to save
- Say "on Windows you need python.exe not python" → codelord offers to capture the correction
- Say "let's study how Leiden community detection works" → codelord researches AND saves findings
- Say "always use bun in this project" → codelord saves to project conventions
- Run `/codelord:sync` after modifying extractor.py → DOCS.md section 5 is regenerated
- Run `/codelord:done` after a session with code changes → warns about stale DOCS.md sections

## Interactions

- [[spec - core workflow - session habits close the loop between vault and code]] — extends `done` with sync check and auto-capture summary
- [[spec - knowledge pipeline - phased processing respects context limits]] — auto-captured notes feed into the same pipeline as `/document` output
- [[spec - knowledge graph maintenance - vault notes stay connected through four dedicated skills]] — auto-captured notes need `/connect` and `/update` passes

## Mapping

- `skills/sync/SKILL.md` — implements `/codelord:sync` docs regeneration and spec drift check
- `skills/using-codelord/SKILL.md` — implements auto-capture detection (study, docs, corrections, preferences)
- `skills/done/SKILL.md` — implements Step 6.5 sync check and uncaptured teaching detection
- `CLAUDE.md` — registers `/codelord:sync` in the skill routing table
