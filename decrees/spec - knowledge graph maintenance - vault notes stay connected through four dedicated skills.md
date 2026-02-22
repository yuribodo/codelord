---
tldr: Spec for the four knowledge graph maintenance skills — connect, update, review, weave
---

# Knowledge Graph Maintenance

The knowledge graph skills keep the vault well-connected over time. New notes
must be linked forward (to what they depend on) and backward (from what should
reference them). Notes must meet quality standards. Missing links must be found.

## Target

A vault note in isolation is useful only to the person who wrote it and only immediately after writing.
A vault note with genuine connections becomes navigable, discoverable, and compounding.
These four skills enforce graph quality at creation time and retroactively.

## Behaviour

- `connect [note]` finds existing notes that should link to or from the new note
- `connect` adds wiki links to both the new note and the notes that reference it
- `update [note]` performs the backward pass — updates older notes to reference the new one
- `update` searches the vault for notes whose claims are informed by the new insight
- `review [note]` runs a quality audit against atomic note rules
- `review` checks: one claim per file, description adds info beyond title, body expands claim, at least one outgoing link
- `weave` scans all vault notes for missing wiki links — plain text references to concepts that have notes but lack `[[]]` syntax
- `weave` presents candidates for linking and applies approved links

## Verification

- Run `/codelord:connect [[note]]` after creating a note — at least one outgoing link added to note
- Run `/codelord:update [[note]]` — older notes referencing the same concept gain backlinks
- Run `/codelord:review [[note]]` on a note that violates atomic rules — failures reported with specific action
- Run `/codelord:weave` on a vault with known plain-text references — candidates presented and applied after confirmation
- `connect` and `update` also run as phases inside the ralph pipeline

## Interactions

- Depends on [[spec - core workflow - session habits close the loop between vault and code]] for vault path
- `connect` and `update` are invoked as phases by [[spec - knowledge pipeline - phased processing respects context limits]]
- `graph` in [[spec - navigation and analysis - spec and vault health are complementary views of drift]] measures the health of the connections these skills create

## Mapping

- `skills/connect/SKILL.md` — implements forward connection pass
- `skills/update/SKILL.md` — implements backward pass for older notes
- `skills/review/SKILL.md` — implements atomic note quality audit
- `skills/weave/SKILL.md` — implements missing wiki link detection and repair
