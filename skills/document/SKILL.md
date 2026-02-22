---
name: document
description: Extract dev knowledge from external sources into vault atomic notes. Accepts URLs, local files, or pasted text. Presents findings for approval before writing anything. Triggers on "/codelord:document", "document this", "extract insights from", "save what I learned from".
user-invocable: true
allowed-tools: Read, Write, Edit, Grep, Glob, Bash, WebFetch, WebSearch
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

Read the `## Vault Configuration` section of the plugin's CLAUDE.md to get the vault path.

If vault path is not configured: `Run /codelord:setup first.` Then stop.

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
