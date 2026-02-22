---
name: pipeline
description: End-to-end source processing. Seed → document (extract) → ralph (full pipeline per claim). One command for complete processing from raw source to connected, reviewed vault notes. Triggers on "/codelord:pipeline", "/pipeline [file]", "process this end to end", "full pipeline".
user-invocable: true
allowed-tools: Read, Write, Edit, Grep, Glob, Bash, Task
metadata:
  author: codelord
  version: "1.0.0"
---

# codelord:pipeline

Full pipeline in one command. Give it a source; it seeds, extracts claims, creates notes, connects them, runs backward pass, and verifies quality. Uses /codelord:ralph for all phases after extraction.

## EXECUTE NOW

**Target: $ARGUMENTS**

Parse:
- File path → run pipeline on that file
- Empty → check $VAULT_PATH/inbox/ for unprocessed files

---

## Step 0: Find Vault Path

Read the vault path from `${CLAUDE_PLUGIN_ROOT}/.codelord-config`.
The file contains one line: `vault_path=<path>`.

```bash
VAULT_PATH=$(grep "^vault_path=" "${CLAUDE_PLUGIN_ROOT}/.codelord-config" 2>/dev/null | cut -d'=' -f2)
```

If the file doesn't exist or VAULT_PATH is empty: stop.

---

## Step 1: Validate Source

Check the target file exists. If target is empty, list `$VAULT_PATH/inbox/` for candidates:

```bash
ls "$VAULT_PATH/inbox/"*.md 2>/dev/null | grep -v "archive"
```

If multiple candidates, ask which to process. If none, report "inbox is empty."

---

## Step 2: Seed

Run the equivalent of `/codelord:seed TARGET`:
1. Check for duplicates (grep queue for same basename)
2. Create archive folder: `$VAULT_PATH/inbox/archive/YYYY-MM-DD-SLUG/`
3. Move/copy source to archive
4. Determine next claim number start
5. Create extract task file at `$VAULT_PATH/ops/queue/SLUG.md`
6. Add extract task to queue.json

Report:
```
Phase 1/4: Seeded
  Archive: $VAULT_PATH/inbox/archive/YYYY-MM-DD-SLUG/
  Task: $VAULT_PATH/ops/queue/SLUG.md
  Claim numbers start at: NNN
```

---

## Step 3: Extract (via ralph)

Spawn a subagent to run the extract phase:
```
Task(
  prompt = "Vault path: VAULT_PATH

  Run /codelord:ralph 1 --type extract
  
  Process the extract task for SLUG from the queue.
  Create per-claim task files and update queue.json.
  Output CODELORD HANDOFF block.",
  description = "extract: SLUG"
)
```

Wait for completion. Parse handoff block.
Re-read queue to find the newly created claim tasks.

Report:
```
Phase 2/4: Extracted
  Claims found: N
  Task files created: N
  Enrichments: M
```

---

## Step 4: Process All Claims (via ralph)

Spawn a subagent to process all claim tasks through the full pipeline:

```
Task(
  prompt = "Vault path: VAULT_PATH

  Run /codelord:ralph [N_CLAIMS] --batch SLUG
  
  Process ALL N_CLAIMS claim tasks from batch SLUG through the full pipeline
  (create → connect → update → review). Use parallel mode if N_CLAIMS > 3.
  Output CODELORD HANDOFF block when all claims are done.",
  description = "ralph: batch SLUG"
)
```

Wait for completion. This is the longest phase — report progress as it comes.

Report:
```
Phase 3/4: Processing claims
  Claims processed: N
  Notes created: N
  Connections added: M
  Backward links added: M
```

---

## Step 5: Verify Completion

Check queue: all tasks from this batch should be `status: "done"`.

```bash
BATCH="SLUG"
PENDING=$(jq --arg b "$BATCH" '[.tasks[] | select(.batch==$b and .status=="pending")] | length' "$VAULT_PATH/ops/queue/queue.json")
echo "PENDING=$PENDING"
```

If pending > 0: offer to continue with `/codelord:ralph N --batch SLUG`.

---

## Step 6: Final Report

```
--=={ codelord:pipeline — complete }==--

  Source: BASENAME
  Batch: SLUG

  Notes created: N
    [list of [[note titles]]]

  Connections: M new wiki links added
  Backward links: K notes updated
  Review: N passed, M need attention

  Run /codelord:graph triangles to find synthesis opportunities across your vault.
  Run /codelord:review --all to audit existing notes.
```

---

## Edge Cases

| Situation | Handling |
|-----------|----------|
| Source already seeded | Report and stop (duplicate protection from seed) |
| Zero claims extracted | Report and stop after extraction |
| Single claim | Skip parallel mode in ralph |
| Process interrupted | Resumable: re-run `/codelord:ralph N --batch SLUG` |
| Large source (>2500 lines) | Seed reports this; extraction runs in chunks |
