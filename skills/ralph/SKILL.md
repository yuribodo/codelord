---
name: ralph
description: Queue processing orchestrator with fresh context per phase. Processes N tasks from the vault queue, spawning isolated subagents via Task tool to prevent context contamination. Supports serial and parallel modes. Triggers on "/codelord:ralph", "/ralph N", "process queue", "run pipeline tasks".
user-invocable: true
allowed-tools: Read, Write, Edit, Grep, Glob, Bash, Task
argument-hint: "N [--parallel] [--batch id] [--type phase] [--dry-run]"
metadata:
  author: codelord
  version: "1.0.0"
---

# codelord:ralph

Queue processor. Spawns one isolated subagent per task phase. Context contamination is prevented by design — each phase gets a fresh context window.

**The lead session’s ONLY job:** read queue → spawn subagent → evaluate return → advance queue → repeat.

## EXECUTE NOW

**Target: $ARGUMENTS**

Parse arguments:
- `N` — number of tasks to process (required unless --dry-run)
- `--parallel` — concurrent workers (max 5), full pipeline per claim
- `--batch [id]` — process only tasks from a specific batch
- `--type [phase]` — process only tasks at a specific phase (create, connect, update, review, extract, enrich)
- `--dry-run` — show what would run without executing
- `--handoff` — output CODELORD HANDOFF block at end
- `--all` — process ALL pending tasks in queue (overrides N)

**START NOW.**

---

## MANDATORY: SUBAGENT SPAWNING IS NOT OPTIONAL

**You MUST use the Task tool to spawn a subagent for EVERY task. No exceptions.**

The entire architecture depends on fresh context isolation per phase. Executing tasks inline:
- Contaminates context (later tasks run on degraded attention)
- Skips handoff capture (learnings are lost)
- Violates the ralph pattern

**If you are about to execute a task directly instead of spawning: STOP. Call the Task tool.**

The lead session only orchestrates. It never executes the work.

---

## Step 0: Find Vault Path

Read the vault path from `${CLAUDE_PLUGIN_ROOT}/.codelord-config`.
The file contains one line: `vault_path=<path>`.

```bash
VAULT_PATH=$(grep "^vault_path=" "${CLAUDE_PLUGIN_ROOT}/.codelord-config" 2>/dev/null | cut -d'=' -f2)
```

If the file doesn't exist or VAULT_PATH is empty: stop.

---

## Step 1: Read Queue State

Read `$VAULT_PATH/ops/queue/queue.json`. Parse phase_order and tasks array.

If queue does not exist or is empty:
```
--=={ codelord:ralph }==--

  Queue is empty. Use /codelord:seed [file] to add sources.
```
Stop.

---

## Step 1b: Show Queue State

Always display current queue state before processing:

```
Queue: X total (Y pending, Z done)
Phase distribution: extract: N | create: N | connect: N | update: N | review: N
```

If `--all` flag is set: set N = count of all pending tasks and proceed.
If N was provided without `--all`: use as-is.

---

## Step 2: Filter Tasks

Build list of actionable tasks where `status == "pending"`. Order by position in tasks array.

Apply filters:
- `--batch [id]`: keep only tasks where `batch == id`
- `--type [phase]`: keep only tasks where `current_phase == phase`

---

## Step 3: Dry Run

If `--dry-run`, show and stop:

```
--=={ codelord:ralph dry-run }==--

  Queue: X total (Y pending, Z done)

  Phase distribution:
    extract: N  |  create: N  |  connect: N  |  update: N  |  review: N

  Next N tasks:
  1. [id] — phase: [current_phase] — [target]
  2. [id] — phase: [current_phase] — [target]
  ...

  Estimated: ~N subagent spawns
```

---

## Step 4: Serial Processing Loop

**Skip to Step 6 if --parallel.**

Process up to N tasks. For each task:

### 4a. Select Next Task

Pick first pending task from filtered list. Extract: `id`, `type`, `file`, `target`, `batch`, `current_phase`, `completed_phases`.

Report:
```
=== Processing task i/N: [id] — phase: [current_phase] ===
Target: [target]
```

### 4b. Build Subagent Prompt

Build prompt based on `current_phase`. Every prompt MUST include:
- Task file path
- Task identity (id, current_phase, target)
- Vault path
- ONE PHASE ONLY constraint
- Output CODELORD HANDOFF block instruction

**extract phase** (type=extract only):
```
Vault path: VAULT_PATH
Task file: VAULT_PATH/ops/queue/FILE

You are processing task ID from the codelord vault queue.
Phase: extract | Source: TARGET

Read the source file from the task file's source field.
Run /codelord:document --handoff on it.
After extraction: create per-claim task files in VAULT_PATH/ops/queue/,
update queue.json with new task entries (1 per claim, current_phase=create, completed_phases=[]).
Output CODELORD HANDOFF block.
ONE PHASE ONLY. Do NOT run create or connect.
```

**create phase**:
```
Vault path: VAULT_PATH
Task file: VAULT_PATH/ops/queue/FILE

You are processing task ID from the codelord vault queue.
Phase: create | Target claim: TARGET

Read the task file for claim content from the ## Extract section.
Create a vault note at VAULT_PATH/notes/[claim-as-filename].md

Note format:
---
description: [one sentence adding scope/mechanism/implication, ≤200 chars, no period]
type: [pattern|decision|technique|trade-off|anti-pattern|learning]
status: active
technology: [if applicable]
topics: ["[[relevant knowledge map]]"]
created: [TODAY]
---

[2-5 sentences expanding the claim with reasoning. Use: because, but, therefore, which means.]

## Related
- [[related note]] — [how it connects]

---
Source: [[BATCH]]

Update the task file's ## Create section with: "Created: VAULT_PATH/notes/[filename].md"
Output CODELORD HANDOFF block.
ONE PHASE ONLY. Do NOT run connect.
```

**connect phase** (build sibling list first):
```
Vault path: VAULT_PATH
Task file: VAULT_PATH/ops/queue/FILE

You are processing task ID from the codelord vault queue.
Phase: connect | Target: TARGET

SIBLING NOTES FROM THIS BATCH (check connections to these):
[list of targets from same batch where completed_phases includes "create"]

Run /codelord:connect --handoff TARGET
During connection finding, check if this note genuinely connects to any sibling above.
Update the task file's ## Connect section.
Output CODELORD HANDOFF block.
ONE PHASE ONLY. Do NOT run update.
```

**update phase** (same sibling list):
```
Vault path: VAULT_PATH
Task file: VAULT_PATH/ops/queue/FILE

You are processing task ID from the codelord vault queue.
Phase: update | Target: TARGET

SIBLING NOTES FROM THIS BATCH:
[same sibling list as connect]

Run /codelord:update --handoff TARGET
This is the backward pass. Find OLDER notes AND sibling notes that should link to TARGET.
Update the task file's ## Update section.
Output CODELORD HANDOFF block.
ONE PHASE ONLY. Do NOT run review.
```

**review phase**:
```
Vault path: VAULT_PATH
Task file: VAULT_PATH/ops/queue/FILE

You are processing task ID from the codelord vault queue.
Phase: review | Target: TARGET

Run /codelord:review --handoff TARGET
Execute recite FIRST (title+description only, predict content, then read body).
Then validate schema. Then check health.
Update the task file's ## Review section.
Output CODELORD HANDOFF block.
This is the final phase for this task.
```

**enrich phase**:
```
Vault path: VAULT_PATH
Task file: VAULT_PATH/ops/queue/FILE

You are processing task ID from the codelord vault queue.
Phase: enrich | Target: TARGET

Read the task file for enrichment details (which existing note to update and what to add).
Edit the target note at VAULT_PATH/notes/TARGET.md to add the new content.
Do not rewrite the note — make targeted additions only.
Update the task file's ## Enrich section.
Output CODELORD HANDOFF block.
ONE PHASE ONLY. Do NOT run connect.
```

### 4c. Spawn Subagent (MANDATORY)

```
Task(
  prompt = [constructed prompt from 4b],
  description = "[current_phase]: [short target]" (5 words max)
)
```

**You MUST call the Task tool here. No exceptions.**

Wait for the subagent to complete. Capture its return.

### 4d. Evaluate Return

1. Look for `=== CODELORD HANDOFF:` and `=== END HANDOFF ===` markers
2. If found: parse Work Done, Learnings, Queue Updates
3. If missing: log warning, continue — work was still done
4. Capture any learnings for final report

### 4e. Advance Queue Phase

Look up `phase_order` from queue header. Find `current_phase` in the array.

**If NOT last phase:**
- Set `current_phase` to next phase
- Append current to `completed_phases`
- Update queue.json

**If last phase (review):**
- Set `status: "done"`
- Set `completed`: current UTC timestamp
- Set `current_phase`: null
- Append to `completed_phases`
- Update queue.json

**For extract tasks ONLY:** Re-read queue after marking done. The document --handoff wrote new task entries. Pick them up for subsequent iterations.

### 4f. Progress Report

```
=== Task [id] complete (i/N) ===
Phase: [current_phase] → [next_phase or "done"]
[If learnings: brief summary]
```

### 4g. Re-filter Tasks

Re-read queue before next iteration. Phase advancement changes eligibility.

---

## Step 5: Post-Batch Cross-Connect (Serial Mode)

After any task reaches "done", check if ALL tasks in its batch are done and batch has 2+ claims.

If yes, spawn ONE cross-connect validation subagent:
```
Task(
  prompt = "Vault path: VAULT_PATH
  
  You are running post-batch cross-connect validation for batch BATCH.
  
  Notes created in this batch:
  [list of all note titles + paths from completed batch tasks]
  
  Verify sibling connections exist between all batch notes.
  Add any connections that were missed because sibling notes did not exist
  yet when earlier claims ran their connect phase.
  Check backward link gaps between siblings.
  Output CODELORD HANDOFF block when done.",
  description = "cross-connect: batch BATCH"
)
```

---

## Step 6: Parallel Mode (--parallel)

**Incompatible with --type.** If both set: report error and stop.

### Architecture
```
Ralph Lead — orchestration only
|
+-- PHASE A: PARALLEL WORKERS (concurrent, up to 5)
|   +-- worker-001: full pipeline for claim 001 (sibling-aware)
|   +-- worker-002: full pipeline for claim 002 (sibling-aware)
|   +-- ...
|
+-- PHASE B: CROSS-CONNECT VALIDATION (one subagent)
```

### 6a. Identify Parallelizable Claims

Find pending claims (not extract tasks). Cap at min(N, 5) concurrent workers.

### 6b. Spawn Workers (All in Parallel)

For each claim, build worker prompt with sibling awareness:

```
Vault path: VAULT_PATH
Claim ID: CLAIM_ID
Task file: VAULT_PATH/ops/queue/FILE
Current phase: CURRENT_PHASE
Completed phases: COMPLETED_PHASES

SIBLING CLAIMS IN THIS BATCH:
[titles of all other claims in same batch]

Process all phases from current_phase onwards (skip completed_phases).
During connect and update phases, check for genuine connections to siblings.
When complete: update queue entry to status "done", report created note title and path.
Output CODELORD HANDOFF block.
```

**Spawn ALL workers in a single message** (parallel Task tool calls).

### 6c. Wait for All Workers (Phase A)

Collect created note titles and paths from all worker completions.

**Phase B cannot start until ALL workers have reported back.**

### 6d. Cross-Connect Validation (Phase B)

Same as Step 5 cross-connect, but explicitly for parallel batch completion.
Skip if only 1 claim was processed.

---

## Step 7: Final Report

```
--=={ codelord:ralph }==--

  Processed: N tasks
    extract: X | create: X | connect: X | update: X | review: X

  Subagents spawned: N [must equal tasks processed]

  Learnings:
    [list from handoff blocks, or "None"]

  Queue state:
    Pending: N | Done: N
    Distribution: create: N | connect: N | update: N | review: N

  Next:
    [if pending tasks remain]: /codelord:ralph N to continue
    [if queue empty]: All tasks processed
```

**Verification:** Subagents spawned MUST equal tasks processed. If not, execution was inline — report as error.

---

## Error Recovery

| Error | Handling |
|-------|----------|
| Subagent crash | Task stays at current_phase — re-running ralph picks it up |
| Queue corruption | Report and stop. Do NOT auto-fix. |
| All tasks blocked | Report which tasks are blocked and why |
| Empty queue | "Queue is empty. Use /codelord:seed to add sources." |

---

## Critical Constraints

**Never:**
- Execute tasks inline (use the Task tool)
- Process more than one phase per subagent
- Retry failed tasks automatically
- Skip queue phase advancement
- Process non-pending tasks

**Always:**
- Spawn subagent via Task tool for every task
- Include sibling note titles in connect and update prompts
- Re-read queue after extract tasks (subagent adds new entries)
- Re-filter tasks between iterations
- Verify subagent count equals task count in final report
