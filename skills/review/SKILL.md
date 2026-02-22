---
name: review
description: Quality verification phase. Three components — recite (cold-read prediction test), validate (schema compliance), check (health diagnostics). Run as final pipeline phase or standalone note audit. Supports --handoff for /codelord:ralph. Triggers on "/codelord:review", "/review [note]", "verify note quality", "check note health".
user-invocable: true
allowed-tools: Read, Write, Edit, Grep, Glob, Bash
metadata:
  author: codelord
  version: "1.0.0"
---

# codelord:review

Combined quality gate. Three components run in sequence: recite first (prediction test), then validate (schema), then check (health). A note passes review when all three pass.

## EXECUTE NOW

**Target: $ARGUMENTS**

Parse:
- Note title → review that note
- `--all` → review all notes in vault/notes/
- `--handoff` flag → output CODELORD HANDOFF block
- No target → ask "Which note should I review?"

---

## Step 0: Find Vault Path

Read the vault path from `${CLAUDE_PLUGIN_ROOT}/.codelord-config`.
The file contains one line: `vault_path=<path>`.

```bash
VAULT_PATH=$(grep "^vault_path=" "${CLAUDE_PLUGIN_ROOT}/.codelord-config" 2>/dev/null | cut -d'=' -f2)
```

If the file doesn't exist or VAULT_PATH is empty: stop.

---

## CRITICAL: Execute in order. Recite MUST run first — reading the full note before recite invalidates the test.

---

## Step 1: RECITE (Description Quality — Cold-Read Prediction)

**Read ONLY the title and description. Do not read the body yet.**

```bash
NOTE_FILE="$VAULT_PATH/notes/$NOTE_TITLE.md"
TITLE=$(basename "$NOTE_FILE" .md)
DESCRIPTION=$(grep "^description:" "$NOTE_FILE" | head -1 | sed 's/description: //')
```

From title + description alone, predict:
- What claim the body makes
- What reasoning it presents
- What examples or evidence it provides
- What related notes it likely links to

Then read the full note body. Compare prediction to reality:

| Prediction accuracy | Meaning |
|--------------------|---------|
| Body matches prediction closely | Description is good — it accurately signals content |
| Body significantly diverges from prediction | Description is misleading — needs rewrite |
| Body has much more than predicted | Description is too sparse — needs enrichment |
| Description could describe ANY note on this topic | Description is too generic — needs specificity |

RECITE result: **PASS** / **WARN** (description could be sharper) / **FAIL** (description misleads or is too generic)

---

## Step 2: VALIDATE (Schema Compliance)

Check required fields and constraints:

```bash
# Check frontmatter
grep "^description:" "$NOTE_FILE" | head -1
grep "^type:" "$NOTE_FILE" | head -1
grep "^status:" "$NOTE_FILE" | head -1
grep "^created:" "$NOTE_FILE" | head -1
```

| Check | Severity | Criteria |
|-------|----------|----------|
| `description` present | FAIL if missing | Required field |
| `description` length | WARN | 50–200 characters |
| `description` no trailing period | WARN | Must not end with `.` |
| `description` adds new info | FAIL | Must not restate the title |
| `type` is valid | WARN | Must be: pattern, decision, technique, trade-off, anti-pattern, learning |
| `status` present | WARN | Should be: active, preliminary, archived |
| `created` date format | WARN | Must be YYYY-MM-DD |
| `topics` field present | WARN | Should link to at least one knowledge map |
| Wiki links in `## Related` | WARN if none | Should link to at least one note |
| Related links have context phrases | WARN | Format: `[[note]] — [reason]`, not just `[[note]]` |

VALIDATE result: **PASS** / **WARN** (fixable issues) / **FAIL** (blocking issues)

---

## Step 3: CHECK (Health Diagnostics)

```bash
NOTE_TITLE_SLUG="$NOTE_TITLE"

# Orphan risk: how many notes link TO this note?
INCOMING=$(grep -rl "\[\[$NOTE_TITLE_SLUG\]\]" "$VAULT_PATH/notes"/*.md 2>/dev/null | grep -v "$NOTE_FILE" | wc -l | tr -d ' ')

# Link resolution: do all [[links]] in this note point to existing files?
grep -oP '\[\[([^\]]+)\]\]' "$NOTE_FILE" | sed 's/\[\[//;s/\]\]//' | while read -r link; do
  [[ ! -f "$VAULT_PATH/notes/$link.md" ]] && echo "DANGLING: $link"
done

# Map coverage: is this note listed in at least one knowledge map?
TOPICS=$(grep "^topics:" "$NOTE_FILE")
```

| Check | Severity | What it means |
|-------|----------|---------------|
| Incoming links = 0 | WARN | Orphan risk — nothing references this note |
| Dangling outgoing links | FAIL | Links to notes that don't exist |
| Not in any knowledge map | WARN | Not discoverable via navigation |
| `created` date > 18 months ago AND `technology` field present | INFO | Note may be stale — tech evolves |
| Body < 2 sentences | WARN | Too sparse to be useful |
| Body > 600 words | INFO | Consider splitting if multiple claims are present |

CHECK result: **PASS** / **WARN** / **FAIL**

---

## Step 4: Apply Clear-Cut Fixes

Auto-fix these without asking:
- Add missing trailing period removal from description
- Normalize `created` date format

Ask before fixing:
- Rewriting description (suggest, don't apply automatically)
- Adding map links (suggest which maps, let user decide)
- Resolving dangling links (might need new note creation)

---

## Step 5: Report

```
--=={ codelord:review }==--

  Note: [[NOTE_TITLE]]

  RECITE:   [PASS | WARN | FAIL] — [brief reason]
  VALIDATE: [PASS | WARN | FAIL] — [N issues]
  CHECK:    [PASS | WARN | FAIL] — [N issues]

  Overall: [PASS | NEEDS ATTENTION | FAIL]

  Issues:
    WARN — description could be more specific: [suggestion]
    WARN — incoming links: 0 (orphan risk — run /codelord:update)
    FAIL — dangling link: [[missing note]] (create or remove)

  Fixes applied: [N auto-fixed | none]
```

If `--handoff` flag, append:
```
=== CODELORD HANDOFF: review ===
Target: NOTE_TITLE

Work Done:
- Recite: [PASS/WARN/FAIL] — [reason]
- Validate: [N issues found, M fixed]
- Check: [PASS/WARN/FAIL] — [issues]
- Overall: [PASS/NEEDS ATTENTION/FAIL]

Files Modified:
- [note file if auto-fixes applied | none]

Learnings:
- [Friction]: NONE
- [Process gap]: NONE

Queue Updates:
- Mark NOTE_TITLE task as done (final phase complete)
=== END HANDOFF ===
```

---

## Batch Mode (--all)

```bash
for f in "$VAULT_PATH/notes"/*.md; do
  grep -q "^type: moc" "$f" && continue  # skip knowledge maps
  TITLE=$(basename "$f" .md)
  # run review on each note
done
```

Report summary:
```
--=={ codelord:review --all }==--

  Notes reviewed: N

  PASS: M
  WARN: K (need attention)
  FAIL: J (blocking issues)

  Top issues:
    - Orphan notes: X (no incoming links)
    - Dangling links: Y total
    - Description quality: Z notes need improvement

  Run /codelord:graph health for structural overview.
```
