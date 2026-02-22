---
name: connect
description: Forward connections phase. Finds connections between a newly created vault note and existing notes, adds inline wiki links, updates knowledge maps. Run after creating a note. Supports --handoff for /codelord:ralph. Triggers on "/codelord:connect", "/connect [note]", "find connections for", "link this note".
user-invocable: true
allowed-tools: Read, Write, Edit, Grep, Glob, Bash
metadata:
  author: codelord
  version: "1.0.0"
---

# codelord:connect

Find genuine connections between a note and the rest of the vault. Add inline wiki links. Update knowledge maps. This is the forward pass — new note reaches out to existing graph.

## EXECUTE NOW

**Target: $ARGUMENTS**

Parse:
- Note title (with or without [[brackets]]) → connect that note
- `--handoff` flag → output CODELORD HANDOFF block at end
- No target → ask "Which note should I connect?"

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
[[ -f "$NOTE_FILE" ]] || { echo "Note not found: $NOTE_TITLE"; exit 1; }
```

Read the full note. Understand:
- What claim it makes (title)
- What technology/domain it covers (from YAML)
- What it already links to (existing `[[links]]`)
- What knowledge maps it's in (`topics` field)

---

## Step 2: Discovery — Dual Pass

Run both in parallel:

**Pass A — Knowledge map exploration:**
```bash
# Find which maps this note's topics point to
grep -r "^type: moc" "$VAULT_PATH/notes"/*.md 2>/dev/null -l
```
For each relevant map, read its Core Ideas section. Note which linked notes are in the same domain.

**Pass B — Keyword search:**
```bash
# Find notes that share key concepts
KEYWORDS=$(grep -oP '\b[A-Z][a-z]{3,}\b|\b[a-z]{5,}\b' "$NOTE_FILE" | sort | uniq -c | sort -rn | head -10 | awk '{print $2}')
for KW in $KEYWORDS; do
  grep -rl "$KW" "$VAULT_PATH/notes"/*.md 2>/dev/null | grep -v "$NOTE_FILE"
done | sort -u
```

Collect all candidates. Deduplicate. Exclude notes already linked from this note.

---

## Step 3: Evaluate Each Candidate

For each candidate note, read its title and description. Apply the connection test:

**Accept a connection when:**
- The connection adds reasoning: "Since [[candidate]], the claim here follows because..."
- The relationship is directional and articulable: extends / contradicts / builds on / enables / is enabled by
- A reader following the link would find it genuinely useful in context

**Reject a connection when:**
- The only relationship is "same topic" — topical proximity is not a connection
- The link would be decorative, not navigational
- The connection only works with a stretch of reasoning

For each accepted connection, determine:
- WHERE in the note to add the link (inline in the body, not just footer)
- HOW to articulate the relationship in the footer

---

## Step 4: Add Inline Links

Edit `$NOTE_FILE`:

1. **Inline links** — weave `[[candidate]]` into the body prose where the concept is referenced
   - Good: "Since [[early returns reduce nesting]], this pattern applies here because..."
   - Bad: just appending `[[candidate]]` to a sentence without integration

2. **Footer update** — add to `## Related` section:
   ```markdown
   - [[candidate note]] — [how it connects: extends / contradicts / enables]
   ```

Use the Edit tool for targeted changes. Do not rewrite the note.

---

## Step 5: Update Knowledge Maps

For each map in the note's `topics` field that the note is NOT yet listed in:

```bash
MAP_NAME=$(echo "$TOPIC" | sed 's/\[\[//;s/\]\]//')
MAP_FILE="$VAULT_PATH/notes/$MAP_NAME.md"
```

Read the map. Add this note to its Core Ideas section:
```markdown
- [[NOTE_TITLE]] — [one phrase on why this note belongs here]
```

If the note is already in the map, skip.

---

## Step 6: Output

Interactive output:
```
--=={ codelord:connect }==--

  Note: [[NOTE_TITLE]]
  Connections added: N

  [[candidate 1]] — extends by adding X
  [[candidate 2]] — contradicts on Y
  [[candidate 3]] — enables Z

  Knowledge maps updated: N
  [Map names if any]
```

If `--handoff` flag, append:
```
=== CODELORD HANDOFF: connect ===
Target: NOTE_TITLE

Work Done:
- Found N connections for [[NOTE_TITLE]]
- Added inline links: [list of linked notes]
- Updated maps: [list of maps]

Files Modified:
- $VAULT_PATH/notes/NOTE_TITLE.md
- [map files if updated]

Learnings:
- [Friction]: NONE
- [Process gap]: NONE

Queue Updates:
- Advance NOTE_TITLE task to update phase
=== END HANDOFF ===
```

---

## Quality Gates

**Articulation gate:** Every connection must be expressible as a sentence. If you cannot say "[[A]] connects to [[B]] because [reason]", the connection is not yet understood well enough to add.

**Prose test:** The link must work in prose: "Since [[candidate]], we can safely..." If the link is awkward in prose, it's not the right place to put it.

**Bidirectional check:** For every added link A→B, consider whether B should also link to A. Add the reverse if the relationship is bidirectional and not already present.

---

## Edge Cases

| Situation | Handling |
|-----------|----------|
| No connections found | Report "No connections found. Note may need more context or vault may be sparse." |
| Note already well-connected | Report existing connections, suggest if any are missing |
| Candidate note not found (dangling) | Skip and report as warning |
| Map file doesn't exist | Create it using the map template, then add the note |
