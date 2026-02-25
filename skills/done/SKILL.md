---
name: done
description: Session close. Writes a session log to the vault, updates the project map's branch context, and promotes any patterns discovered during the session. Run at the end of every productive session.
user-invocable: true
allowed-tools: Read, Write, Edit, Bash
metadata:
  author: codelord
  version: "1.0.0"
---

# codelord:done

Persist what was learned. The Lord's memory is finite — what isn't written is forgotten.

## EXECUTE NOW

**Optional note: $ARGUMENTS**

Run the detection block immediately, then synthesize and write.

---

## Step 1: Detect Context

```bash
TIMESTAMP=$(date +%Y%m%d-%H%M%S)
ISO_TS=$(date +%Y-%m-%dT%H:%M:%S)
TODAY=$(date +%Y-%m-%d)

# Git context
if git rev-parse --git-dir > /dev/null 2>&1; then
  BRANCH=$(git rev-parse --abbrev-ref HEAD 2>/dev/null || echo "no-branch")
  REPO_ROOT=$(git rev-parse --show-toplevel 2>/dev/null || echo "")
  REPO_NAME=$(basename "$REPO_ROOT" 2>/dev/null || echo "")
else
  BRANCH="no-branch"
  REPO_NAME=""
fi

# Sanitize branch name for filesystem
BRANCH_SAFE=$(echo "$BRANCH" | tr '/' '-')

echo "TIMESTAMP=$TIMESTAMP"
echo "TODAY=$TODAY"
echo "BRANCH=$BRANCH"
echo "BRANCH_SAFE=$BRANCH_SAFE"
echo "REPO_NAME=$REPO_NAME"
```

---

## Step 2: Find Vault Path

Read the vault path from `${CLAUDE_PLUGIN_ROOT}/.codelord-config`.
The file contains one line: `vault_path=<path>`.

```bash
VAULT_PATH=$(grep "^vault_path=" "${CLAUDE_PLUGIN_ROOT}/.codelord-config" 2>/dev/null | cut -d'=' -f2)
```

If the file doesn't exist or VAULT_PATH is empty: proceed without vault operations (still write session summary to output).

SESSION_FILE = `$VAULT_PATH/ops/sessions/$TIMESTAMP-$BRANCH_SAFE.md`

---

## Step 3: Synthesize Session

Review the current conversation and extract:

**Worked on** — specific tasks, files, or problems addressed. What was actually done (not planned). Be concrete. 2-5 items.

**Decisions made** — choices made with brief rationale. 0-3 items. Omit if none.

**Open questions** — unresolved questions for the next session. 0-3 items. Omit if none.

**Follow-up tasks** — concrete next actions. 0-5 items. Must always appear even if empty.

**Patterns discovered** — generalizable insights worth promoting to vault. 0-3 items. Omit if none.

**Exit condition:** If no meaningful work happened (only orientation or nothing substantive):
```
--=={ codelord:done }==--

  Nothing to record — no substantive work in this session.
```
Then stop.

---

## Step 4: Write Session Log

Create `$VAULT_PATH/ops/sessions/` if it doesn't exist. Write to SESSION_FILE:

```markdown
---
session_id: TIMESTAMP
timestamp: ISO_TS
branch: BRANCH
project: REPO_NAME
type: session
---

# Session: TIMESTAMP

**Branch:** BRANCH
**Project:** REPO_NAME

## Worked On

- <item>

## Decisions Made

- <decision> — <rationale>

## Open Questions

- <question>

## Follow-Up Tasks

- [ ] <task>

[## Patterns Discovered

- <pattern> — consider /codelord:remember to promote]

[## Notes

<$ARGUMENTS if non-empty>]
```

Rules:
- Omit any section with no content (except Worked On and Follow-Up Tasks — always present)
- Use REPO_NAME as project; use "vault" if working in the vault itself

---

## Step 5: Update Project Map

If REPO_NAME is non-empty and `$VAULT_PATH/projects/$REPO_NAME.md` exists:

Update the `## Active Branch Context` section:
- Update `**Branch:**` to current branch
- Append to `## Session History`: `- TODAY: <one-line session summary>`
- Update any completed tasks in `### Open Items` section

Use targeted edits — do not rewrite the entire file.

---

## Step 6: Promote Patterns (Inline)

If patterns were discovered in Step 3, present each one for quick inline capture.

For each pattern, present:

```
  Pattern found: "<pattern claim>"
  Category: <inferred category: pattern | decision | learning | reference>
  Promote to vault? (yes / no / modify)
```

For each confirmed pattern, create the atomic note directly using the Write tool:

- Filename: `$VAULT_PATH/notes/<kebab-case-title>.md`
- Template:

```markdown
---
description: <one sentence adding info beyond the title, no period>
type: <pattern|decision|learning|reference>
technology: [<tech if applicable, else omit>]
topics: [<topic keywords>]
created: TODAY
---

# <title as prose claim>

<2-3 sentences expanding on the claim with concrete context>
```

Report: `  ✓ Captured: vault/notes/<filename>.md`

Do NOT run duplicate checks inline — if the note conflicts with an existing one, it can be resolved later with `/codelord:review`.

For "modify": ask what to change, then re-present.
For "no": skip that pattern silently.

After all patterns processed:

```
  Patterns promoted: N/M
```

If no patterns were found in Step 3, skip this step entirely.

---

## Step 7: Output

```
--=={ codelord:done }==--

  Session recorded: ops/sessions/TIMESTAMP-BRANCH_SAFE.md
  Worked on:
    - <item 1>
    - <item 2>
  [Project map updated: vault/projects/REPO_NAME.md]
  [Patterns promoted: N/M inline]

  Next session: /codelord:vault to reload context.
```
