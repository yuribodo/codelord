---
tags: [observability, pattern]
created: 2024-02-05
---

# Structured Logging Pattern

JSON-structured logs with consistent fields across all services.

## Required Fields

- `timestamp`: ISO 8601
- `level`: debug/info/warn/error
- `service`: service name
- `trace_id`: distributed tracing ID
- `message`: human-readable message

## Rules

- Never log sensitive data (tokens, passwords, PII)
- Log at boundaries, not inside loops
- Use correlation IDs for request tracing

## Relacionado

Feeds into [[monitoring-setup]] dashboards.
Error logs follow [[error-handling]] format.
