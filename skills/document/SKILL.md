---
name: document
description: Extract dev knowledge from external sources into vault atomic notes. Accepts URLs, local files, or pasted text. Presents findings for approval before writing anything. Triggers on "/codelord:document", "document this", "extract insights from", "save what I learned from".
user-invocable: true
allowed-tools: Read, Write, Edit, Grep, Glob, Bash, WebFetch, WebSearch
metadata:
  author: codelord
  version: "1.0.0"
---

# codelord:document

You read something. You want the key insights in your vault. This skill extracts the reasoning, not just the facts — atomic notes you can link from, build on, and find next session.

## EXECUTE NOW

**Target: $ARGUMENTS**

Parse immediately:
- URL (`https://...`) → fetch and extract
- File path → read and extract
- Empty → ask what to document

**START NOW.**

---

## Step 1: Find Vault Path

Read the vault path from `${CLAUDE_PLUGIN_ROOT}/.codelord-config`.
The file contains one line: `vault_path=<path>`.

```bash
VAULT_PATH=$(grep "^vault_path=" "${CLAUDE_PLUGIN_ROOT}/.codelord-config" 2>/dev/null | cut -d'=' -f2)
```

If the file doesn't exist or VAULT_PATH is empty: `Run /codelord:setup first.` Then stop.

---

## Step 2: Load Source

**If URL:**
```
Fetching: [URL]
```
Use WebFetch to retrieve the content. If fetch fails, ask the user to paste the content directly.

**If file path:**
Read the file. If it exceeds 2500 lines, process in chunks of ~800 lines — announce this upfront.

**If empty:**
Ask: "What would you like to document? Paste a URL, a file path, or the text directly."

---

## Step 3: Orient Against Existing Notes

Before extracting, scan what already exists to avoid duplicates and spot enrichment opportunities:

```bash
# Get titles and descriptions of existing notes
for f in "$VAULT_PATH/notes/"*.md 2>/dev/null; do
  [[ -f "$f" ]] && echo "$(basename "$f" .md) — $(grep "^description:" "$f" | head -1 | sed 's/description: //')"
done
```

Hold this list in mind during extraction. If you find something similar to an existing note, that's an enrichment opportunity — not a skip.

---

## Step 4: Extract Insights

Hunt for content worth capturing as atomic dev notes.

**What to extract:**

| Category | What it looks like | Output |
|----------|-------------------|--------|
| Pattern | A recurring solution to a recurring problem | atomic note |
| Decision | A design choice with lasting implications | atomic note |
| Technique | A concrete way to do something | atomic note |
| Trade-off | X vs Y — when to prefer which | atomic note |
| Anti-pattern | What breaks, what to avoid, failure modes | atomic note |
| Enrichment | Adds detail to an existing vault note | enrichment task |

**The extraction question (ask for every candidate):**
> "Would I benefit from being able to link to this next session?"

If YES → extract. If NO → skip (and be sure it's truly off-topic, not just "obvious").

**What NOT to extract:**
- Pure summaries with no extractable reasoning
- Project-specific details that don't generalize
- Content you would never reference again

**For dev-relevant sources: be generous.** Near-duplicates are enrichment opportunities, not skips. "We already know this" means you need the articulation, not that you should skip.

---

## Step 5: Present Findings

Show the extraction plan before writing anything:

```
--=={ codelord:document }==--

  Source: [title or URL or filename]

  Found N insights:

  NEW NOTES (N):
  1. "[claim as prose title]"
     Type: pattern | decision | technique | trade-off | anti-pattern
     → [one sentence on why this is worth capturing]

  2. "[claim as prose title]"
     ...

  ENRICHMENTS (N — adds to existing notes):
  1. [[existing note title]] — source adds [what specifically]
  2. ...

  SKIPPED (N):
  - [brief reason — only if genuinely not worth capturing]

  Create these notes? (yes / select numbers / no)
```

**Wait for approval. Never auto-write.**

---

## Step 6: Write Approved Notes

For each approved note, write to `$VAULT_PATH/notes/<title>.md`:

**Title rules:**
- Lowercase, spaces, no filesystem-breaking punctuation (`. * ? + [ ] ( ) { } | \ ^`)
- The title IS the claim — "Since [[title]], we can safely..."
- "this note argues that [title]" must make grammatical sense

**Template:**

```markdown
---
description: <one sentence adding scope, mechanism, or implication beyond the title — no period, ≤200 chars>
type: pattern | decision | technique | trade-off | anti-pattern | learning
status: active
technology: <primary tech, or omit if language-agnostic>
topics: ["[[relevant knowledge map]]"]
created: YYYY-MM-DD
---

<2-5 sentences expanding the claim. Show WHY it's true, what it enables, what breaks without it.
Use connective words: because, but, therefore, which means. Not a how-to — an expansion of the title's claim.>

## Related
- [[related note]] — [how this connects: extends / contradicts / builds on]

---
Source: <URL or filename>
```

**For enrichments:** edit the existing note directly — add the new content without altering the existing structure.

---

## Step 7: Update Knowledge Maps

For each note created, check if a relevant knowledge map exists in `$VAULT_PATH/notes/`:

```bash
grep -rl "^type: moc" "$VAULT_PATH/notes"/ 2>/dev/null
```

If a relevant map exists, add the new note to its Core Ideas section:
```markdown
- [[new note title]] — [one phrase on why it belongs here]
```

If no relevant map exists and 3+ new notes cluster around a topic, offer to create one.

---

## Step 8: Output

```
--=={ codelord:document — done }==--

  Created: N notes in vault/notes/
    - [[note 1]]
    - [[note 2]]
    ...
  Enriched: N existing notes
  Maps updated: N

  Run /codelord:graph triangles to find new synthesis opportunities.
```

---

## Edge Cases

| Situation | Handling |
|-----------|----------|
| URL fetch fails | Ask user to paste content directly |
| Source is code (not prose) | Extract architectural decisions and patterns from structure/comments |
| Source is very long (>2500 lines) | Process in chunks, announce upfront, merge findings at end |
| User pastes raw text | Treat as file content, proceed normally |
| All candidates are duplicates | Report enrichment opportunities; don't create redundant notes |
| Source is in another language | Extract and write notes in English (the vault language) |

---

## Handoff Mode (--handoff flag)

When invoked with `--handoff` (by `/codelord:ralph`), the extraction flow changes:

1. Steps 1-5 run identically (load source, orient, extract, present findings)
2. User approval is still required — ralph shows extraction results before proceeding
3. **Instead of creating notes directly**, create per-claim task files in `$VAULT_PATH/ops/queue/`
4. Update `$VAULT_PATH/ops/queue/queue.json` with new task entries
5. Output CODELORD HANDOFF block

### Per-Claim Task Files

Read `next_claim_start` from the extract task file (`$VAULT_PATH/ops/queue/SLUG.md`) to get the starting claim number.

For each approved claim, create `$VAULT_PATH/ops/queue/SLUG-NNN.md`:

```markdown
---
claim: "[the claim as a sentence]"
classification: closed | open
source_task: SLUG
semantic_neighbor: "[related existing note title]" | null
---

# Claim NNN: [claim title]

Source: [[SLUG]] 

## Extract Notes

[Why this claim was extracted. Type. What it adds. If semantic neighbor found, why it's DISTINCT not duplicate.]

---

## Create
(to be filled by create phase)

## Connect
(to be filled by connect phase)

## Update
(to be filled by update phase)

## Review
(to be filled by review phase)
```

### Queue Updates

Add one entry per claim to `$VAULT_PATH/ops/queue/queue.json`:

```json
{
  "id": "claim-NNN",
  "type": "claim",
  "status": "pending",
  "target": "[claim title]",
  "batch": "SLUG",
  "file": "SLUG-NNN.md",
  "current_phase": "create",
  "completed_phases": [],
  "created": "[ISO timestamp]"
}
```

For enrichments:
```json
{
  "id": "enrich-NNN",
  "type": "enrichment",
  "status": "pending",
  "target": "[existing note title]",
  "source_detail": "[what to add]",
  "batch": "SLUG",
  "file": "SLUG-NNN.md",
  "current_phase": "enrich",
  "completed_phases": [],
  "created": "[ISO timestamp]"
}
```

### CODELORD HANDOFF Output

After creating task files and updating queue:

```
=== CODELORD HANDOFF: extract ===
Target: SLUG

Work Done:
- Extracted N claims from SOURCE
- Created claim files: SLUG-NNN.md through SLUG-MMM.md
- Created M enrichment files (if any)

Files Modified:
- $VAULT_PATH/ops/queue/SLUG-NNN.md ... (claim files)
- $VAULT_PATH/ops/queue/queue.json

Learnings:
- [Friction]: NONE
- [Process gap]: NONE

Queue Updates:
- Mark extract task SLUG: done
- Created N claim entries (current_phase: create)
- Created M enrichment entries (current_phase: enrich)
=== END HANDOFF ===
```
