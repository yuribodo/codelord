---
tags: [database, pattern, operations]
created: 2024-02-20
---

# Database Migration Strategy

Forward-only migrations with rollback scripts.

## Rules

1. Every schema change is a migration file
2. Migrations are idempotent
3. Destructive changes require two-phase deploy
4. Always test migrations against production-size data

## Two-Phase Destructive Changes

1. Deploy code that handles both old and new schema
2. Run migration
3. Deploy code that only handles new schema
4. Clean up compatibility code

## Relacionado

All migrations target [[db-postgres]].
Run as init containers in [[deploy-docker]] pipeline.
