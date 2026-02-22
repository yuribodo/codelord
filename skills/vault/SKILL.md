---
name: vault
description: 80/20 context loader. Loads project map and directly relevant notes at session start. Reports what was loaded. Offer to create project map if none exists.
user-invocable: true
allowed-tools: Read, Glob, Bash
metadata:
  author: codelord
  version: "1.0.0"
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
```
--=={ codelord:vault }==--

  Project: PROJECT
  No project map found at vault/projects/PROJECT.md

  Would you like me to create one? (yes / no)
  It will take the template from generators/project-template.md.
```

If user says yes: create the project map from the template, then continue.
If user says no: report that no context was loaded and stop.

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
