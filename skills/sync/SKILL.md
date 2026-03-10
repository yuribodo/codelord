---
name: sync
description: Regenerate stale DOCS.md sections from current code and check spec drift after code changes. Detects which files changed, matches them to DOCS.md sections and spec mappings, then regenerates documentation with confirmation. Supports --init (generate from scratch), --since <ref> (custom git ref), --all (regenerate everything).
user-invocable: true
allowed-tools: Read, Write, Edit, Grep, Glob, Bash
metadata:
  author: codelord
  version: "1.0.0"
---

# codelord:sync

Code changed. Documentation didn't. This skill fixes that. It detects what moved, regenerates the stale DOCS.md sections from actual code, and validates specs whose mapped files were touched.

Drift between spec and code is technical debt's invisible cousin.

## EXECUTE NOW

**Arguments: $ARGUMENTS**

Parse flags:
- No args → detect changed files, sync stale sections, check spec drift
- `--init` → generate DOCS.md from scratch for the current project
- `--since <ref>` → use `<ref>` instead of HEAD as the git baseline
- `--all` → regenerate all DOCS.md sections regardless of changes

---

## Step 1: Detect Context

```bash
if git rev-parse --git-dir > /dev/null 2>&1; then
  REPO_ROOT=$(git rev-parse --show-toplevel)
  PROJECT=$(basename "$REPO_ROOT")
  BRANCH=$(git rev-parse --abbrev-ref HEAD 2>/dev/null || echo "unknown")
else
  echo "ERROR: Not a git repository. /codelord:sync requires git."
  exit 1
fi

echo "REPO_ROOT=$REPO_ROOT"
echo "PROJECT=$PROJECT"
echo "BRANCH=$BRANCH"
```

---

## Step 2: Find Changed Files

Determine the git ref to diff against. Default is HEAD. If `--since <ref>` was provided, use that ref instead.

```bash
GIT_REF="HEAD"  # or the --since value if provided

# Committed changes since ref
git diff --name-only "$GIT_REF" 2>/dev/null || true

# Staged but not yet committed
git diff --cached --name-only 2>/dev/null || true

# Untracked files (new files not yet added)
git ls-files --others --exclude-standard 2>/dev/null || true
```

Combine all three lists into a deduplicated set of CHANGED_FILES.

If `--all` flag is set: skip change detection entirely — all source files are considered changed.

If `--init` flag is set: skip change detection — proceed directly to Step 4.

If CHANGED_FILES is empty and no flags are set:
```
--=={ codelord:sync }==--

  No changes detected since HEAD.
  Use --since <ref> for a different baseline, or --all to regenerate everything.
```
Then stop.

---

## Step 3: Find DOCS.md Files

```bash
# Find all DOCS.md files, excluding vendored directories
find "$REPO_ROOT" -name "DOCS.md" \
  -not -path "*/node_modules/*" \
  -not -path "*/.git/*" \
  -not -path "*/venv/*" \
  -not -path "*/.venv/*" \
  -not -path "*/dist/*" \
  -not -path "*/build/*" \
  2>/dev/null
```

If no DOCS.md files exist and `--init` was NOT passed:
```
--=={ codelord:sync }==--

  No DOCS.md files found. Run /codelord:sync --init to generate one.
```
Then stop.

---

## Step 4: Handle --init (Generate DOCS.md From Scratch)

If `--init` flag is set:

1. Identify all source files in the project (excluding vendored dirs, configs, and non-source files)
2. Group files by directory or module
3. For each source file, read it and generate a documentation section

**Section format:**
```markdown
## N. filename.ext — Title

**Path:** `relative/path/to/filename.ext`

**Purpose:** One-line description of what this file does.

**Key exports / interfaces:**
- `exportName` — brief description
- `ClassName` — brief description

**Internal logic:**
Brief description of the main flow, algorithm, or state management.

**Dependencies:**
- `import-source` — what it provides
```

Write the complete DOCS.md to `$REPO_ROOT/DOCS.md` (or the appropriate subdirectory if the project has multiple packages).

Present the generated file for confirmation before writing:
```
Generated DOCS.md with N sections.
Preview the first 3 sections? (yes / no)
Write to REPO_ROOT/DOCS.md? (yes / no / path)
```

After writing, skip to Step 7 (output).

---

## Step 5: Match Changed Files to DOCS.md Sections

DOCS.md sections use the format: `## N. filename.ext — Title`

For each DOCS.md found in Step 3:
1. Read the DOCS.md file
2. Parse section headers to extract the filename from each `## N. filename.ext — Title` pattern
3. Match CHANGED_FILES against these filenames
4. A section is **stale** if its source file appears in CHANGED_FILES

If `--all` flag is set: mark every section as stale.

Report:
```
DOCS.md: relative/path/DOCS.md
  Sections: N total, M stale

  Stale:
    - ## 3. auth.py — Authentication
    - ## 7. router.ts — API Router

  Unchanged: N-M sections
```

If no sections are stale:
```
--=={ codelord:sync }==--

  All DOCS.md sections are up to date.
  Checking specs...
```
Then skip to Step 6.

---

## Step 6: Regenerate Stale Sections

For each stale section:

1. Read the current source file
2. Read the existing DOCS.md section for that file
3. Regenerate the section from the actual code, following the same format as the existing section
4. Present a diff preview:

```
--- DOCS.md ## 3. auth.py — Authentication
+++ Regenerated from current code

  [show meaningful differences — not the entire section, just what changed]

  Key changes:
    - New export: `validate_token()` added
    - Removed: `legacy_auth()` no longer exists
    - Updated: `create_session()` now accepts optional `ttl` parameter

Apply this update? (yes / no / edit)
```

- **yes**: apply the edit to DOCS.md using targeted Edit (not full rewrite)
- **no**: skip this section
- **edit**: let the user modify before applying

Process sections one at a time. After each confirmation, apply immediately.

Track: UPDATED_COUNT, SKIPPED_COUNT

---

## Step 7: Check Spec Drift

Find specs in the project:
```bash
SPEC_DIR=""
[[ -d "$REPO_ROOT/specs" ]] && SPEC_DIR="$REPO_ROOT/specs"
[[ -d "$REPO_ROOT/decrees" ]] && SPEC_DIR="$REPO_ROOT/decrees"

if [ -n "$SPEC_DIR" ]; then
  ls "$SPEC_DIR"/*.md 2>/dev/null
fi
```

If no spec directory exists, skip this step.

For each spec file:
1. Read the spec and find its `## Mapping` section
2. The Mapping section lists files that implement the spec's behaviours
3. Check if any mapped file appears in CHANGED_FILES
4. If yes: re-read the spec's `## Behaviour` claims and validate them against the current code

For each spec with touched mapping files:

```
Spec: decrees/feature-name.md
  Mapped files changed: [list]

  Validating behaviour claims...

  [PASS] "Users can reset their password via email" --- still implemented in auth.py:45
  [WARN] "Rate limiting applies to all auth endpoints" --- rate_limit decorator missing from new endpoint at router.py:112
  [FAIL] "Sessions expire after 24 hours" --- TTL changed to 48h in auth.py:78, spec says 24h

  Action needed:
    - WARN: Add rate limiting to new endpoint, or update spec if intentional
    - FAIL: Update spec to reflect 48h TTL, or revert code to 24h
```

Severity:
- **PASS**: behaviour claim matches code
- **WARN**: behaviour claim is ambiguous or partially missing (new code path not covered)
- **FAIL**: code directly contradicts a spec claim

---

## Step 8: Output

```
--=={ codelord:sync }==--

  Project: PROJECT (BRANCH)
  Changed files: N
  [Baseline: GIT_REF]

  DOCS.md sync:
    Sections updated: UPDATED_COUNT
    Sections skipped: SKIPPED_COUNT
    [Sections unchanged: N]

  Spec drift:
    Specs checked: N
    [All claims validated | N warnings, M failures]
    [Spec actions needed:]
    [  - decrees/feature.md: update TTL claim (24h -> 48h)]

  [No DOCS.md found --- run /codelord:sync --init to generate]
  [No specs found --- run /codelord:spec to create specs]
```

---

## Edge Cases

| Situation | Handling |
|-----------|----------|
| Not a git repo | Error and stop --- sync requires git for change detection |
| No DOCS.md exists, no --init | Suggest running with --init |
| DOCS.md section references a deleted file | Mark section as orphaned, suggest removal |
| New file has no DOCS.md section | Report as undocumented, offer to append a new section |
| Spec has no Mapping section | Skip spec drift check for that spec, note it in output |
| Binary files in changed list | Skip --- only process text/source files |
| Very large diff (>50 files) | Summarize by directory, ask user which areas to sync |
| DOCS.md section format doesn't match expected pattern | Warn and skip --- don't attempt to parse non-standard sections |
| --init on a project that already has DOCS.md | Warn that existing DOCS.md will be overwritten, require confirmation |
