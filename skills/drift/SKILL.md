---
name: drift
description: Detect divergence between the vault's knowledge and project reality. Three modes — spec/vault (do project specs contradict vault patterns?), vault/code (do vault patterns match actual code conventions?), staleness (are vault notes about current-project tech up to date?). Unique to codelord — bridges spec-driven dev and knowledge vault. Triggers on "/codelord:drift", "check drift", "spec vs vault", "are my specs aligned".
user-invocable: true
allowed-tools: Read, Write, Edit, Grep, Glob, Bash
metadata:
  author: codelord
  version: "1.0.0"
---

# codelord:drift

Read-only divergence analysis. Bridges the two sides of codelord: specs (what the project intends) and vault (what is known about the technology). Three modes find three types of divergence.

This skill is unique to codelord — neither arscontexta nor eidos alone can do this. It requires knowing both the project's specs AND the vault's knowledge.

## EXECUTE NOW

**Target: $ARGUMENTS**

Parse:
- No args → run all three modes
- `spec` → spec/vault mode only
- `code` → vault/code mode only
- `stale` → staleness mode only
- `recent [N]` → scope to vault notes modified in last N days

---

## Step 0: Find Vault and Project Context

Read the vault path from `${CLAUDE_PLUGIN_ROOT}/.codelord-config`.
The file contains one line: `vault_path=<path>`.

```bash
VAULT_PATH=$(grep "^vault_path=" "${CLAUDE_PLUGIN_ROOT}/.codelord-config" 2>/dev/null | cut -d'=' -f2)
```

If the file doesn't exist or VAULT_PATH is empty: `Run /codelord:setup first.` Stop.

```bash
# Current project
if git rev-parse --git-dir > /dev/null 2>&1; then
  PROJECT=$(basename "$(git rev-parse --show-toplevel)")
  REPO_ROOT=$(git rev-parse --show-toplevel)
fi

# Spec directory
SPEC_DIR=""
[[ -d "$REPO_ROOT/specs" ]] && SPEC_DIR="$REPO_ROOT/specs"
[[ -d "$REPO_ROOT/decrees" ]] && SPEC_DIR="$REPO_ROOT/decrees"

# Project map
PROJECT_MAP="$VAULT_PATH/projects/$PROJECT.md"

echo "PROJECT=$PROJECT"
echo "SPEC_DIR=$SPEC_DIR"
echo "PROJECT_MAP=$PROJECT_MAP"
```

---

## Mode 1: Spec/Vault — Do project specs contradict vault patterns?

*"The spec says to do X, but the vault says X is an anti-pattern"*

### Step 1: Read Relevant Vault Notes

From the project map (`$VAULT_PATH/projects/$PROJECT.md`), read the `## Vault Knowledge Applied Here` section. Load those vault notes.

Also search for vault notes matching the project's tech stack:
```bash
# Find vault notes about technologies used in this project
STACK_TECH=$(grep "technology:" "$VAULT_PATH/projects/$PROJECT.md" 2>/dev/null | head -5)
grep -rl "$STACK_TECH" "$VAULT_PATH/notes"/*.md 2>/dev/null | head -20
```

### Step 2: Read Project Specs

```bash
ls "$SPEC_DIR"/*.md 2>/dev/null
```
Read each spec. Extract key design decisions from Behaviour and Design sections.

### Step 3: Compare

For each spec design decision, check if any vault note makes a contradicting claim:

| Divergence type | Example |
|----------------|---------|
| Spec chooses approach vault marks as anti-pattern | Spec: "use class components for state" / Vault note: "class components are superseded by hooks for state management" |
| Spec omits a pattern the vault says is required | Spec has no error boundary mention / Vault note: "React apps without error boundaries crash silently in production" |
| Spec architecture contradicts vault's known trade-offs | Spec: "fetch on every render" / Vault note: "repeated fetches without caching degrade UX measurably" |

### Step 4: Report Spec/Vault Findings

```
Spec/Vault Divergences (N):

1. [[vault note: X is anti-pattern]] ↔ spec/feature-name.md
   Spec decision: [what the spec says]
   Vault says: [what the vault note claims]
   Severity: [LOW: cosmetic | MEDIUM: affects quality | HIGH: likely bug]
   Action: Update spec to align with vault pattern, or update vault note if spec is intentionally diverging

2. ...
```

---

## Mode 2: Vault/Code — Do vault patterns match actual code conventions?

*"The vault says to use X pattern, but the code uses Y"*

### Step 1: Read Vault Patterns for This Project's Stack

Load vault notes from the project map's `## Vault Knowledge Applied Here` section.

### Step 2: Sample the Codebase

```bash
# Sample representative source files
find "$REPO_ROOT/src" -name "*.ts" -o -name "*.tsx" -o -name "*.py" 2>/dev/null | \
  grep -v node_modules | grep -v dist | head -20
```

Read 3-5 representative files from different areas of the codebase.

### Step 3: Compare Vault Patterns to Code Reality

For each vault pattern that applies to this project's tech stack, check if the code follows it:

| Check | How |
|-------|-----|
| Named pattern is used | Search for the pattern's signature in sampled code |
| Anti-pattern is avoided | Search for the anti-pattern's signature |
| Convention is followed | Check naming, structure, imports |

### Step 4: Report Vault/Code Findings

```
Vault/Code Divergences (N):

1. [[vault note]] vs actual code
   Vault pattern: [what vault says to do]
   Code reality: [what the code actually does]
   Location: [file:line if specific]
   Action: Either update code to follow vault pattern, or update vault note if project intentionally differs

2. ...
```

---

## Mode 3: Staleness — Are vault notes about this project's tech up to date?

*"This vault note was written in 2023 about React 17 patterns, project is on React 19"*

### Step 1: Get Project Tech Stack

```bash
# From package.json
cat "$REPO_ROOT/package.json" 2>/dev/null | grep -E '"react"|"next"|"vue"|"svelte"|"typescript"' | head -10
```

### Step 2: Find Vault Notes About Those Technologies

```bash
grep -rl "technology:" "$VAULT_PATH/notes"/*.md 2>/dev/null | xargs grep -l "[tech]" 2>/dev/null
```

### Step 3: Check Age and Specificity

For each vault note about a project technology:
- Read the `created` date
- Check if the note references version-specific behavior
- Flag notes older than 18 months AND about fast-moving technologies

Fast-moving technologies (flag if >12 months old): React, Next.js, TypeScript, Tailwind, Prisma, Drizzle, Vite, SvelteKit, Vue 3, Bun, Deno

Stable technologies (flag if >36 months old): PostgreSQL, Redis, REST principles, SQL patterns, CSS fundamentals

### Step 4: Report Staleness Findings

```
Potential Stale Notes (N):

1. [[vault note title]] (created: YYYY-MM-DD, technology: X)
   Note says: [key claim]
   Current version in project: [version from package.json]
   Flag: [specific concern — e.g., "React 17 class pattern, project on React 19"]
   Action: Review and update if claim no longer applies

2. ...
```

---

## Combined Report

When running all three modes:

```
--=={ codelord:drift }==--

  Project: PROJECT
  Vault notes about this project's stack: N
  Specs found: N

  Spec/Vault:   [N divergences | CLEAN]
  Vault/Code:   [N divergences | CLEAN]
  Staleness:    [N potential stale notes | CLEAN]

  Overall drift level: LOW | MODERATE | SIGNIFICANT

  ─────────────────────────────────────────────

  [Mode 1 findings if any]
  [Mode 2 findings if any]
  [Mode 3 findings if any]

  ─────────────────────────────────────────────

  Actionable items:
  1 - Update spec: [spec] diverges from vault pattern [[X]]
  2 - Review note: [[Y]] may be stale (created N months ago)
  3 - Update code: [[Z]] pattern not followed in [file]

  Which to act on? (all / numbers / skip)
```

This skill is read-only. It never modifies specs, vault notes, or code automatically. All actions require explicit confirmation.

---

## Edge Cases

| Situation | Handling |
|-----------|----------|
| No spec directory | Skip Mode 1, report "No specs/ directory found. Run /codelord:spec to create specs." |
| No project map | Run staleness check only; offer to create project map via /codelord:scan |
| No vault notes for this stack | Report "No vault notes about [tech] found. Build vault with /codelord:document and /codelord:remember." |
| No divergences found | "No drift detected — specs, vault, and code are aligned." |
