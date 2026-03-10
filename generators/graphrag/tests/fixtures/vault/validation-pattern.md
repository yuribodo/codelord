---
tags: [quality, pattern, api]
created: 2024-02-12
---

# Input Validation Pattern

Validate at the boundary, trust internally.

## Layers

1. **Schema validation**: JSON Schema or Zod at API entry
2. **Business rules**: Domain-specific validation in service layer
3. **Database constraints**: Final safety net

## Rules

- Validate early, fail fast
- Return specific error messages with field paths
- Never trust client-side validation alone

## Relacionado

Applied to all [[api-design]] endpoints.
Validation errors follow [[error-handling]] format.
