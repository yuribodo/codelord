---
tags: [pattern, reliability]
created: 2024-02-01
---

# Error Handling Pattern

Centralize error handling at the boundary layer. Internal code throws,
boundary catches and transforms.

## Rules

1. Never swallow errors silently
2. Log at the boundary, not internally
3. Transform errors to user-friendly messages at the API layer
4. Use error codes, not just messages

## Relacionado

Works with [[logging-pattern]] for structured error context.
The [[retry-logic]] handles transient errors before they reach the boundary.
