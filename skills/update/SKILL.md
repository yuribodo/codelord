---
name: update
description: Backward connections phase. Finds existing vault notes that should link to a newly created note but don't. Adds links FROM older notes TO the new one. Supports --handoff for /codelord:ralph. Triggers on "/codelord:update", "/update [note]", "backward pass", "update old notes".
user-invocable: true
allowed-tools: Read, Write, Edit, Grep, Glob, Bash
metadata:
  author: codelord
  version: "1.0.0"
---

# codelord:update

The backward pass. A new note exists — now find older notes that should reference it but don't yet know about it. Update them with forward links to the new note.

This is the complement to `/codelord:connect`: connect makes the new note reach out; update makes old notes reach in.

## EXECUTE NOW

**Target: $ARGUMENTS**

Parse:
- Note title → backward pass for that note
- `--handoff` flag → output CODELORD HANDOFF block
- `--since Nd` → scope to notes created in the last N days
- `--sparse` → only update notes with 0 outgoing links
- No target → ask "Which note should I run the backward pass for?"

---

## Step 0: Find Vault Path

Read the vault path from `${CLAUDE_PLUGIN_ROOT}/.codelord-config`.
The file contains one line: `vault_path=<path>`.

```bash
VAULT_PATH=$(grep "^vault_path=" "${CLAUDE_PLUGIN_ROOT}/.codelord-config" 2>/dev/null | cut -d'=' -f2)
```

If the file doesn't exist or VAULT_PATH is empty: stop.

---

## Step 1: Read the Note

```bash
NOTE_TITLE="$TARGET"
NOTE_FILE="$VAULT_PATH/notes/$NOTE_TITLE.md"
```

Read the full note. Extract:
- Core claim (title)
- Technology domain (from YAML fields)
- Key concepts mentioned
- Knowledge maps it belongs to

---

## Step 2: Find Candidate Notes to Update

Build a list of notes that might benefit from linking to this note.

```bash
NOTES_DIR="$VAULT_PATH/notes"

# Find notes that do NOT already link to this note
for f in "$NOTES_DIR"/*.md; do
  [[ "$(basename "$f" .md)" == "$NOTE_TITLE" ]] && continue
  grep -q "\[\[$NOTE_TITLE\]\]" "$f" && continue
  echo "$f"
done > /tmp/candidates.txt
```

Apply scope filters:
- `--since Nd`: filter by `created` date in YAML frontmatter
- `--sparse`: `grep -l "^## Related" candidates | xargs grep -cP "\[\[" | awk -F: '$2 < 2'`

For a reasonable backward pass, focus on:
1. Notes in the same knowledge maps as the target
2. Notes mentioning the same technology
3. Notes whose claims the target extends, contradicts, or builds on

---

## Step 3: Evaluate Each Candidate

For each candidate note, read title, description, and the section most likely to reference the target.

**Add a backward link when:**
- The candidate's claim is STRENGTHENED by referencing the target: "...and since [[target]], this holds even in X case"
- The candidate references a concept the target articulates more precisely
- The candidate was written BEFORE the target existed and would have linked to it if it had

**Do NOT add a backward link when:**
- The relationship is trivial (both mention the same technology without conceptual connection)
- The candidate's argument doesn't change by knowing the target exists
- Adding the link would feel forced or decorative

---

## Step 4: Add Backward Links

For each candidate where a genuine backward link exists:

1. Find the specific sentence or section in the candidate where the target concept is referenced
2. Add the wiki link inline: `"...which means [[NOTE_TITLE]] applies here directly"`
3. Update the candidate's `## Related` footer section

Use the Edit tool for targeted changes. Do not rewrite candidate notes.

---

## Step 5: Output

Interactive output:
```
--=={ codelord:update }==--

  Note: [[NOTE_TITLE]]
  Backward links added: N

  Updated notes:
    [[older note 1]] — now links to [[NOTE_TITLE]] (added in: [section])
    [[older note 2]] — now links to [[NOTE_TITLE]] (added in: [section])

  Candidates reviewed: M
  Skipped (no genuine connection): M-N
```

If `--handoff` flag, append:
```
=== CODELORD HANDOFF: update ===
Target: NOTE_TITLE

Work Done:
- Reviewed M existing notes for backward links to [[NOTE_TITLE]]
- Added N backward links
- Updated notes: [list]

Files Modified:
- [list of updated note files]

Learnings:
- [Friction]: NONE
- [Process gap]: NONE

Queue Updates:
- Advance NOTE_TITLE task to review phase
=== END HANDOFF ===
```

---

## Edge Cases

| Situation | Handling |
|-----------|----------|
| No backward links warranted | Report "No backward links added — existing notes don't reference this concept." |
| Many candidates (>50) | Process first 50 most related; note that more exist |
| Candidate note is a knowledge map | Only add link if the map should explicitly reference this note in Core Ideas |
| Circular link risk | Check: do not add A→B if B already links to A AND A already links to B (bidirectional already covered) |
