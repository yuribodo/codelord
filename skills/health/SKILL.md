---
name: health
description: Vault and project health check. Runs graph analysis, drift detection, and missing link scan in sequence. Produces a single consolidated report. Triggers on "/codelord:health", "vault health", "check health", "how is my vault".
user-invocable: true
allowed-tools: Read, Write, Edit, Grep, Glob, Bash
metadata:
  author: codelord
  version: "1.0.0"
---

# codelord:health

One command. Full picture. Combines graph analysis, drift detection, and link integrity into a single consolidated report so you don't have to run three separate skills.

## EXECUTE NOW

Run immediately on invocation.

---

## Step 1: Find Vault Path

Read the vault path from `${CLAUDE_PLUGIN_ROOT}/.codelord-config`.
The file contains one line: `vault_path=<path>`.

```bash
VAULT_PATH=$(grep "^vault_path=" "${CLAUDE_PLUGIN_ROOT}/.codelord-config" 2>/dev/null | cut -d'=' -f2)
```

If the file doesn't exist or VAULT_PATH is empty:
```
Run /codelord:setup first.
```
Then stop.

---

## Step 2: Graph Health

Run the equivalent of `/codelord:graph health` inline:

- Count total notes in `$VAULT_PATH/notes/`
- Count orphaned notes (no incoming links from any other note)
- Count dangling links (wiki links pointing to non-existent notes)
- Count notes with no outgoing wiki links

---

## Step 3: Drift Detection

Run the equivalent of `/codelord:drift` (all three modes) inline:

- **Spec/Vault**: do project specs contradict vault patterns?
- **Vault/Code**: do vault patterns match actual code conventions?
- **Staleness**: are vault notes about current tech up to date?

Capture count of divergences per mode.

---

## Step 4: Link Weave Check

Run the equivalent of `/codelord:weave` inline:

- Search vault notes for plain-text references to other note titles that should be wiki links
- Capture total count and top 3 candidates

---

## Step 5: Consolidated Report

```
--=={ codelord:health }==--

  Vault: VAULT_PATH
  Notes: N total

  ── Graph ──────────────────────────────────
  Orphans:        N  [CLEAN | WARN]
  Dangling links: N  [CLEAN | WARN]
  No outgoing:    N  [CLEAN | WARN]

  ── Drift ──────────────────────────────────
  Spec/Vault:     [CLEAN | N divergences]
  Vault/Code:     [CLEAN | N divergences]
  Stale notes:    [CLEAN | N to review]

  ── Links ──────────────────────────────────
  Missing wiki:   N candidates

  ───────────────────────────────────────────
  Overall: HEALTHY | NEEDS ATTENTION | CRITICAL

  Priority actions:
  1. [highest impact action]
  2. [second action]
  3. [third action]

  Run /codelord:graph, /codelord:drift, or /codelord:weave for details.
```

**Scoring:**
- **HEALTHY**: all categories clean, or at most 1-2 minor warnings (orphans ≤ 2, dangling ≤ 1, stale ≤ 2)
- **NEEDS ATTENTION**: 3+ warnings, or any single mode with significant findings
- **CRITICAL**: orphans > 10% of total notes, dangling links > 5, or HIGH severity spec/code divergences

---

## Edge Cases

| Situation | Handling |
|-----------|----------|
| No vault notes yet | Report "0 notes — vault is empty. Start with /codelord:document or /codelord:remember." |
| No spec directory | Skip drift Mode 1, note "No specs/ found" |
| No project map | Skip drift Modes 1-2, run staleness only |
| All clean | Report HEALTHY with "Nothing to action." |
