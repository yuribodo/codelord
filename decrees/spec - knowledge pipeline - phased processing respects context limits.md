---
tldr: Spec for the four pipeline skills — seed, document, ralph, pipeline
---

# Knowledge Pipeline

The pipeline skills process external sources (articles, docs, posts) into atomic
vault notes. Sources are queued, processed in isolated phases to respect context
limits, and connected to the existing knowledge graph.

## Target

Large sources cannot be fully processed in a single context window without degrading quality.
The pipeline is designed around this constraint: each phase (extract, create, connect, update, review)
runs in its own isolated context so attention is never diluted across all phases at once.

## Behaviour

- `seed` queues a source URL or file path for full pipeline processing
- `seed` appends a task to `vault/ops/queue/queue.json` with phases: create, connect, update, review
- `seed` checks for duplicates before adding — same source cannot be queued twice
- `document` processes a single source immediately without going through the queue
- `document` extracts claims and creates atomic notes in one session
- `ralph N` processes exactly N phases from the queue, one phase at a time in isolated context
- `ralph` reads the queue, executes the next pending phase, marks it done, and stops
- `pipeline [file]` runs the full seed → extract → connect → update → review cycle for a file
- `pipeline` processes each phase sequentially using subagents, each in its own isolated context window

## Design

The queue is a JSON file at `vault/ops/queue/queue.json`. Each task has a status field
that advances through the phase order. `ralph` is the atomic unit of queue processing —
it processes one phase and outputs a handoff block that the next invocation can parse.
`pipeline` orchestrates ralph calls via the Task tool so the full cycle can run unattended.

## Verification

- Run `/codelord:seed [file]` — task appears in `queue.json` with status "pending", archive folder created
- Run `/codelord:seed [file]` a second time with same source — duplicate rejected with message
- Run `/codelord:document [file]` — atomic notes created in `vault/notes/` without touching the queue
- Run `/codelord:ralph 1` — exactly one phase processed, status advances, handoff block output
- Run `/codelord:pipeline [file]` — source seeded, extracted, all claim notes created, connected, and reviewed; all tasks end at status "done"

## Interactions

- Depends on [[spec - core workflow - session habits close the loop between vault and code]] for vault path
- Created notes feed into [[spec - knowledge graph maintenance - vault notes stay connected through four dedicated skills]] — connect and update phases run as part of the pipeline

## Mapping

- `skills/seed/SKILL.md` — implements queue entry creation
- `skills/document/SKILL.md` — implements single-source immediate processing
- `skills/ralph/SKILL.md` — implements phased queue processing
- `skills/pipeline/SKILL.md` — implements full pipeline orchestration
