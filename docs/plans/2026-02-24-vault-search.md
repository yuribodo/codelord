# Vault Search Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Add `/codelord:search` — a skill that finds relevant vault notes through multi-dimensional grep + LLM reranking when the user describes a task or problem.

**Architecture:** Three files change: a new SKILL.md defines the 7-step search pipeline, a routing row in CLAUDE.md registers the skill in the routing table, and a routing line in session-start.sh makes the hook remind Claude to invoke search on task descriptions. No index, no embeddings, no external dependencies — live grep + LLM reranking only.

**Tech Stack:** Bash (grep, ls), Markdown SKILL.md (Claude instruction files), YAML frontmatter

---

## Context for the implementer

codelord is a Claude Code plugin. All "code" is markdown files interpreted by Claude — there is no compiled code, no test runner, no language server. The SKILL.md files are procedural instructions Claude reads and follows. "Testing" means reading the file back and verifying the markdown is correct and the logic is coherent.

The vault is a personal git repo at a path stored in `.codelord-config`. Skills reference it via `$VAULT_PATH`. Claude reads this at runtime using bash commands embedded in the SKILL.md.

Existing skill files to use as reference for structure and tone:
- `skills/vault/SKILL.md` — how vault context loading works (similar Step 1 pattern)
- `skills/remember/SKILL.md` — how atomic note creation works (referenced in Step 7)
- `skills/done/SKILL.md` — how session context is synthesized (similar intent inference)

---

## Task 1: Create `skills/search/SKILL.md`

**Files:**
- Create: `skills/search/SKILL.md`

**Step 1: Understand the skill structure**

Read one existing skill to internalize the pattern before writing:
```bash
cat skills/vault/SKILL.md
```

Every skill has:
1. YAML frontmatter (`---` block) with `name`, `description`, `user-invocable`, `allowed-tools`, and `metadata`
2. A title line (`# codelord:skill-name`)
3. A one-liner tagline
4. `## EXECUTE NOW` section to force immediate execution
5. Numbered steps with clear instructions

**Step 2: Create `skills/search/` directory and write the skill**

Create `skills/search/SKILL.md` with this exact content:

```markdown
---
name: search
description: Vault search. Finds relevant notes through intent classification, multi-dimensional grep, and LLM reranking. Run when the user describes a task, problem, or technical question.
user-invocable: true
allowed-tools: Read, Bash, Glob, Grep
metadata:
  author: codelord
  version: "1.0.0"
---

# codelord:search

The vault knows more than what's linked. This skill finds it.

## EXECUTE NOW

**Query: $ARGUMENTS**

Run all steps immediately. Do not ask for clarification first.

---

## Step 1: Load vault path and repo root

```bash
VAULT_PATH=$(grep "^vault_path=" "${CLAUDE_PLUGIN_ROOT}/.codelord-config" 2>/dev/null | cut -d'=' -f2)
REPO_ROOT=$(git rev-parse --show-toplevel 2>/dev/null || pwd)
NOTES_DIR="$VAULT_PATH/notes"
```

If VAULT_PATH is empty: output `codelord: vault not configured — run /codelord:setup` and stop.
If NOTES_DIR does not exist or is empty: output `codelord: no notes in vault yet` and stop.

---

## Step 2: Classify intent

From `$ARGUMENTS`, classify the user's intent into one of these categories:

| Intent | Description | Note types to prioritize | Fields to weight |
|--------|-------------|--------------------------|------------------|
| `implementation` | Building or adding a feature | `pattern`, `how-to` | technology, topics |
| `design` | Architecture or trade-off decision | `decision`, `trade-off` | topics |
| `debug` | Diagnosing or fixing a problem | `learning`, `anti-pattern` | technology, body |
| `learning` | Understanding a concept | `reference` | title, topics, body |

Output the classified intent before continuing:
```
Intent: implementation
```

---

## Step 3: Extract keywords

Extract 3–5 search terms from `$ARGUMENTS`. Rules:
- Use the nouns and technical terms — not verbs or filler words
- Include abbreviations if they're likely to appear in notes (e.g. "jwt" not "json web token")
- Singular form preferred (e.g. "token" not "tokens")

Output the keywords before continuing:
```
Keywords: jwt, auth, token, stateless
```

---

## Step 4: Multi-dimensional search

Run three grep passes using the keywords from Step 3. For each keyword, run:

**Layer 1 — filename (weight: high)**
```bash
ls "$NOTES_DIR/" | grep -i "KEYWORD"
```

**Layer 2 — frontmatter (weight: high)**
```bash
grep -rl "topics:.*KEYWORD\|technology:.*KEYWORD" "$NOTES_DIR/" 2>/dev/null
```

**Layer 3 — body (weight: medium)**
```bash
grep -ril "KEYWORD" "$NOTES_DIR/" 2>/dev/null
```

Repeat for each keyword. Collect all file paths. Deduplicate. Assign weights:
- Found in Layer 1 or 2: high priority
- Found only in Layer 3: medium priority
- Not found: discard

If no candidates found after all keywords: output `No matching notes found for: KEYWORDS` and stop.

---

## Step 5: LLM reranking

For each candidate file (highest priority first, cap at 10 candidates):

1. Read the file
2. Evaluate its connection to `$ARGUMENTS` — ask: "Does this note directly inform what the user is trying to do?"
3. Classify as one of:
   - **Direct** — genuinely addresses the user's task or problem
   - **Related** — useful context that might apply
   - **Superficial** — keyword overlap only, not actually relevant

Discard "Superficial" candidates silently. Keep "Direct" and "Related".

If qmd MCP tool is available (`mcp__qmd__vector_search`):
- Run `mcp__qmd__vector_search` with the user's description as query
- Merge results with grep candidates before reranking
- Apply same Direct/Related/Superficial classification

---

## Step 6: Present results

Output:

```
--=={ codelord:search }==--

  Query: "$ARGUMENTS"
  Intent: INTENT
  Keywords: KEYWORDS

  Found N relevant notes:

  [direct]
  1. [[note-filename]]
     "One sentence: why this note is directly relevant"

  [related]
  2. [[note-filename]]
     "One sentence: how this note applies"

  Load direct automatically. Load related? (yes / no / 1 2 3)
```

If no "related" notes exist, omit that section and the prompt.
If no notes at all passed reranking: output `No relevant notes found.` and stop.

---

## Step 7: Load confirmed notes into context

- **Direct** notes: read immediately, no confirmation needed
- **Related** notes: read only the ones the user confirms (by "yes", "no", or number list)

After loading, output:
```
  Loaded: N notes into context

  Proceed with your task — relevant vault knowledge is now active.
```

Do not summarize the loaded notes. Just confirm they are in context.
```

**Step 3: Verify the file**

Read `skills/search/SKILL.md` back and confirm:
- YAML frontmatter is valid (name, description, user-invocable: true, allowed-tools, metadata)
- 7 numbered steps are present and in correct order
- The output format block at Step 6 uses the `--=={ codelord:search }==--` banner
- No placeholder text left unfilled

**Step 4: Commit**

```bash
git add skills/search/SKILL.md
git commit -m "feat: add /codelord:search skill — multi-dimensional grep + LLM reranking"
```

---

## Task 2: Add search routing to `CLAUDE.md`

**Files:**
- Modify: `CLAUDE.md` (the codelord one at repo root, not `~/CLAUDE.md`)

**Step 1: Read the current routing table**

Read `CLAUDE.md` lines 88–108 to see the current codelord skills routing table.

The table currently has these rows (among others):
```
| Session start in a known project | `/codelord:vault` |
| Before any implementation work | `/codelord:spec` |
```

**Step 2: Add the search routing row**

The new row to add:

```
| User describes a task, problem, or technical question | `/codelord:search [description]` |
```

Insert it between `| Session start in a known project | ...` and `| Before any implementation work | ...`.

The routing table section after the edit should look like:

```markdown
| First time installing codelord | `/codelord:setup` |
| Starting work in an unfamiliar codebase | `/codelord:scan` |
| Session start in a known project | `/codelord:vault` |
| User describes a task, problem, or technical question | `/codelord:search [description]` |
| Before any implementation work | `/codelord:spec` |
```

**Step 3: Verify**

Read the routing table section back. Confirm:
- The new row is present
- The table markdown is valid (pipes aligned enough to be readable)
- No other rows were accidentally modified

**Step 4: Commit**

```bash
git add CLAUDE.md
git commit -m "feat: add search routing rule to CLAUDE.md skill table"
```

---

## Task 3: Add search routing to `hooks/session-start.sh`

**Files:**
- Modify: `hooks/session-start.sh`

**Step 1: Read the current EXTREMELY_IMPORTANT block**

Read `hooks/session-start.sh`. The routing table inside the EXTREMELY_IMPORTANT block currently looks like:

```
| Before any implementation work | /codelord:spec |
| User shares an article/doc/post | /codelord:document |
| Pattern worth capturing discovered | /codelord:remember |
| Exploring unfamiliar codebase | /codelord:scan |
| Spec/vault/code seem out of sync | /codelord:drift |
| Session ending productively | /codelord:done |
```

**Step 2: Add the search routing row**

Add one row to this table. Insert after the vault row (the directive to invoke `/codelord:vault` appears as the first instruction — the table below is for per-request routing). Insert the new row between the first row and "Before any implementation work":

```
| When the user describes a task, problem, or technical question | /codelord:search [description] |
```

The table after the edit should look like:

```
| Before any implementation work | /codelord:spec |
| When the user describes a task, problem, or technical question | /codelord:search [description] |
| User shares an article/doc/post | /codelord:document |
| Pattern worth capturing discovered | /codelord:remember |
| Exploring unfamiliar codebase | /codelord:scan |
| Spec/vault/code seem out of sync | /codelord:drift |
| Session ending productively | /codelord:done |
```

**Step 3: Verify**

Read `hooks/session-start.sh` back. Confirm:
- The new table row is present inside the `cat << 'EOF' ... EOF` heredoc block
- The heredoc is still syntactically valid (no unescaped quotes inside, EOF on its own line)
- The `<EXTREMELY_IMPORTANT>` and `</EXTREMELY_IMPORTANT>` tags are intact
- No other lines were accidentally changed

**Step 4: Commit**

```bash
git add hooks/session-start.sh
git commit -m "feat: add search routing to session-start hook directive"
```

---

## Final verification

After all three tasks are committed, do a quick end-to-end sanity check:

**Check skill is discoverable:**
```bash
ls skills/search/
# Expected: SKILL.md
```

**Check CLAUDE.md routing table has search:**
```bash
grep "codelord:search" CLAUDE.md
# Expected: one line with the routing row
```

**Check session-start.sh routing table has search:**
```bash
grep "codelord:search" hooks/session-start.sh
# Expected: one line with the routing row
```

**Check git log:**
```bash
git log --oneline -5
# Expected: 3 new commits visible
```

No additional build step, lint, or test runner exists — the files are markdown interpreted by Claude. The final check is reading the SKILL.md and confirming the 7-step flow is coherent and complete.
