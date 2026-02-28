# Contributing to codelord

codelord is spec-first. That applies to contributions too.

## Before you code

1. **Open an issue first.** Describe the problem or feature. Get alignment before writing anything.
2. **Write the spec before the implementation.** If your change adds or modifies a skill, the spec goes in `decrees/` and must be approved before code is written.

## Pull requests

Every PR must include:

- The spec that governs the change (new file in `decrees/` or updated existing spec)
- The implementation that matches the spec
- No silent drift — if the spec and code diverge, surface it explicitly

## Skill standards

Each skill lives in `skills/<name>/SKILL.md`. A valid skill file must have:

- A clear trigger section — when should this skill be invoked?
- Step-by-step execution instructions the agent follows literally
- An output format section with an example
- No speculation — instructions must be deterministic

## Commit style

```
type(scope): short description

fix(hooks): use bash prefix for cross-platform hook invocation
docs(contributing): add contributing guidelines
chore(license): add MIT LICENSE file
```

Types: `feat`, `fix`, `docs`, `chore`, `refactor`, `test`

## The one rule

Code without a spec is noise.
