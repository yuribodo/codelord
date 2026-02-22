# Atomic Note Template

Use this template when creating vault notes via `/codelord:remember`.

## Template

```markdown
---
description: <one sentence adding info beyond title, no period>
type: pattern | decision | learning | reference | how-to
status: preliminary | active
technology: <primary tech or omit if language-agnostic>
topics: ["[[knowledge map name]]"]   # omit if no maps exist yet
created: YYYY-MM-DD
---

<body: 2-5 sentences expanding the claim made in the title>

## Related
- [[related note]] — how this connects
```

## Rules

- **Title = the claim** — the filename is the note's proposition. "Since [[title]], we can safely..."
- **One insight per file** — if you find yourself writing "also..." or "similarly...", split into two notes
- **description must add new info** — don't restate the title. Add scope, mechanism, or implication
- **Body expands the claim** — 2-5 sentences. Not a summary, not a how-to. An expansion of the title's claim.
- **Every note links forward** — at least one `[[wiki link]]` to a related note or knowledge map
- **topics field connects to maps** — use `["[[map name]]"]` to make the note discoverable. Omit if your vault has no knowledge maps yet.

## Examples

Good title: `early returns reduce nesting and make conditions easier to scan`
Bad title: `early returns` (not a claim) or `use early returns` (imperative, not propositional)

Good description: `Applies to any language with return/break; prevents pyramid of doom in conditional-heavy functions`
Bad description: `About early returns in functions` (restates title)
