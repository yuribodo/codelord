---
name: vault
description: 80/20 context loader. Loads project map and directly relevant notes at session start. With a query argument, routes to GraphRAG semantic search. Reports what was loaded. Offer to create project map if none exists.
user-invocable: true
allowed-tools: Read, Glob, Bash
metadata:
  author: codelord
  version: "2.0.0"
---

# codelord:vault

Load the essential context for the current project and task. Context is finite — load only what this session actually needs.

## EXECUTE NOW

Run this immediately on invocation.

---

## Step 1: Find Vault Path

Read the vault path from `${CLAUDE_PLUGIN_ROOT}/.codelord-config`.
The file contains one line: `vault_path=<path>`.

```bash
VAULT_PATH=$(grep "^vault_path=" "${CLAUDE_PLUGIN_ROOT}/.codelord-config" 2>/dev/null | cut -d'=' -f2)
```

If the file doesn't exist or VAULT_PATH is empty:
```
--=={ codelord:vault }==--

  Vault not configured. Run /codelord:setup first.
```
Then stop.

---

## Step 1.5: Query Routing (GraphRAG)

After finding the vault path, check if `$ARGUMENTS` contains a query string.

**Parse flags from `$ARGUMENTS`:**
- `--local [query]` → force local search
- `--global [query]` → force global search
- `--raw [query]` → force grep fallback
- `[query]` (no flag) → auto-classify

**If `$ARGUMENTS` has a query string** (i.e., it's not empty and not just flags):

1. Check if `$VAULT_PATH/.graphrag/index.db` exists:
   - If **not**: warn and fall back to raw mode
   - If **exists but stale** (>7 days): warn but proceed

2. Determine Python path:
```bash
GRAPHRAG_DIR="${CLAUDE_PLUGIN_ROOT}/generators/graphrag"
if [ -f "$GRAPHRAG_DIR/venv/Scripts/python.exe" ]; then
  PYTHON="$GRAPHRAG_DIR/venv/Scripts/python.exe"
elif [ -f "$GRAPHRAG_DIR/venv/Scripts/python" ]; then
  PYTHON="$GRAPHRAG_DIR/venv/Scripts/python"
elif [ -f "$GRAPHRAG_DIR/venv/bin/python" ]; then
  PYTHON="$GRAPHRAG_DIR/venv/bin/python"
else
  PYTHON=""
fi
```

3. Run the query:

**If `PYTHON` is empty:** skip the Python query. Output:
```
--=={ codelord:vault — search (raw) }==--

GraphRAG venv not found. Run /codelord:index to set up semantic search.
Falling back to raw grep search.
```
Then execute a raw grep search (same as `--raw` mode) instead, and present results using the raw fallback format below. Do **not** attempt to run the Python command.

**If `PYTHON` is set:**
```bash
# Build JSON payload safely from shell variables (handles backslashes, quotes, special chars)
JSON_INPUT=$("$PYTHON" -c "import json,sys; print(json.dumps({'query': sys.argv[1], 'vault_path': sys.argv[2], 'graphrag_dir': sys.argv[3], 'mode': sys.argv[4]}))" "$QUERY_TEXT" "$VAULT_PATH" "$GRAPHRAG_DIR" "$MODE")

echo "$JSON_INPUT" | "$PYTHON" -c "
import sys, json
args = json.load(sys.stdin)
sys.path.insert(0, args['graphrag_dir'])
from query import search
result = search(
    query=args['query'],
    vault_path=args['vault_path'],
    mode=args['mode'],
)
print(json.dumps({
    'mode': result.mode,
    'entities': result.entities,
    'relationships': result.relationships,
    'community_summary': result.community_summary,
    'global_answer': result.global_answer,
    'themes': result.themes,
    'source_notes': result.source_notes,
    'query_time_ms': result.query_time_ms,
}, default=str))
"
```

**Note**: The JSON payload is built via `json.dumps` in Python so all values (backslashes, quotes, special characters) are properly escaped. No manual string interpolation needed.

4. Present results:

**For local search results:**
```
--=={ codelord:vault — search }==--

## Found: [entity name]
[description]

## How it connects
[relationships with neighbors]

## Cluster context
[community summary]

## Source notes
[[note-1]], [[note-2]]

(query time: Xms)
```

**For global search results:**
```
--=={ codelord:vault — search }==--

## Answer
[synthesized answer]

## Themes identified
- [theme] (clusters: X, Y)

## Source notes
[[note-a]], [[note-b]]

(query time: Xms)
```

**For raw fallback:**
```
--=={ codelord:vault — search (raw) }==--

Found in N notes:
- [[note-1]]
- [[note-2]]

Note: Run /codelord:index to enable semantic search.
```

Then **stop** — do not continue to Steps 2-6 when handling a query.

**If `$ARGUMENTS` is empty:** continue to Step 2 (original behavior, 100% preserved).

---

## Step 2: Determine Current Project

```bash
# Get current project name
if git rev-parse --git-dir > /dev/null 2>&1; then
  PROJECT=$(basename "$(git rev-parse --show-toplevel)")
else
  PROJECT=$(basename "$(pwd)")
fi
echo "PROJECT=$PROJECT"
```

---

## Step 3: Load Project Map

Check for project map at `$VAULT_PATH/projects/$PROJECT.md`.

**If project map exists:**
- Read it fully
- Note which notes it explicitly links to in `## Vault Knowledge Applied Here`
- Note current branch context from `## Active Branch Context`

**If project map does NOT exist:**

Output:
```
--=={ codelord:vault }==--

  Project: PROJECT
  No project map found — run /codelord:scan to create one.
```

Then continue with Step 5 (check for existing specs). Do not stop or ask a question.

---

## Step 4: Load Relevant Notes (On-Demand Only)

From the project map's `## Vault Knowledge Applied Here` section, identify linked notes.

For each linked note:
- Only read it if it is **directly relevant to the current task**
- Skip notes that are general reference — the project map summary is enough
- Never preload speculatively

Rule: if you would not reference this note in the next 10 minutes of work, skip it.

---

## Step 5: Check for Existing Spec

```bash
# Check for spec directory in current project
SPEC_DIR="specs"
if [ -d "decrees" ]; then
  SPEC_DIR="decrees"
fi

if [ -d "$SPEC_DIR" ]; then
  echo "SPEC_DIR=$SPEC_DIR"
  ls "$SPEC_DIR"/*.md 2>/dev/null | head -10
else
  echo "NO_SPEC_DIR=true"
fi
```

Note whether specs exist for the current task. This informs Step 6's output.

---

## Step 6: Report

```
--=={ codelord:vault }==--

  Project: PROJECT
  Loaded: vault/projects/PROJECT.md
  Notes loaded: N (list titles if N > 0)
  [Notes skipped: M — not relevant to current task]

  Active branch: BRANCH
  [Current phase: PHASE if found in project map]

  [Specs: SPEC_DIR/ found — N specs exist]
  [Specs: none found — run /codelord:spec before implementing]
```

Keep the output concise. The user should be able to read it in 5 seconds.

---

## What to Skip

- `vault/self/` — only relevant when working inside the vault itself
- `vault/ops/` — operational; only read if the user asks about methodology
- Notes not linked in the project map
- Notes linked but not relevant to the current task
