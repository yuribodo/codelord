---
tldr: Spec for the five core session skills — setup, vault, spec, done, remember
---

# Core Workflow

The core workflow skills implement the three daily habits that make codelord work:
start with context, code with a spec, end with persistence. Together they close
the loop between sessions so knowledge accumulates over time.

## Target

Without a consistent session loop, knowledge earned in one session is lost by the next.
These five skills make the loop explicit and automated: configure once, load at start,
spec before code, persist at end, promote what generalizes.

## Behaviour

- `setup` runs once on first install, creates the vault, and writes the vault path to `.codelord-config`
- `vault` loads the project map and directly relevant notes at session start — nothing more
- `vault` reports what was loaded in under 5 seconds of reading
- `vault` offers to create a project map if none exists for the current project
- `spec` creates or reviews a spec before any implementation work begins
- `spec` surfaces drift between spec claims and current Mapping entries
- `done` writes a session log to `vault/ops/sessions/` at end of every productive session
- `done` updates the project map's Active Branch Context and Session History
- `done` offers pattern promotion when generalizable insights were discovered
- `remember` promotes a generalizable pattern from the current project to the vault as an atomic note
- `remember` checks for duplicates before creating a new note
- `remember` updates the project map's Patterns Promoted section after capture

## Design

The vault path is written to `.codelord-config` in the plugin root (not to CLAUDE.md).
This file is gitignored so each user maintains their own local copy.
All skills that need the vault path read it from `${CLAUDE_PLUGIN_ROOT}/.codelord-config`
via `grep "^vault_path=" ... | cut -d'=' -f2`.

## Verification

- Run `/codelord:setup` in a clean environment — vault is created, `.codelord-config` is written, not CLAUDE.md
- Run `/codelord:vault` — loads project map if it exists, offers to create one if not, completes in under 10 seconds
- Run `/codelord:spec` — asks what you are working on, creates spec in `decrees/` if present, else `specs/`
- Run `/codelord:done` — session log appears in `vault/ops/sessions/`, project map session history is updated
- Run `/codelord:remember "pattern claim"` — atomic note created in `vault/notes/`, project map updated

## Interactions

- [[spec - knowledge pipeline - phased processing respects context limits]] — pipeline skills use the same `.codelord-config` vault path mechanism
- [[spec - navigation and analysis - spec and vault health are complementary views of drift]] — drift skill reads specs from `decrees/` written by this workflow
- [[spec - knowledge graph maintenance - vault notes stay connected through four dedicated skills]] — notes created by `remember` feed into the graph maintenance cycle

## Mapping

- `skills/setup/SKILL.md` — implements setup wizard and vault creation
- `skills/vault/SKILL.md` — implements 80/20 context loading
- `skills/spec/SKILL.md` — implements spec creation, review, and drift check
- `skills/done/SKILL.md` — implements session close and log writing
- `skills/remember/SKILL.md` — implements atomic note capture and promotion
