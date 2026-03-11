---
tags: [database, technology, persistence]
created: 2024-01-12
---

# PostgreSQL as Primary Database

PostgreSQL for all relational data. No exceptions.

## Why PostgreSQL

- JSONB for semi-structured data
- Full-text search built-in
- Extensions ecosystem (PostGIS, pg_trgm)
- Proven at scale

## Conventions

- Use migrations for all schema changes (see [[migration-strategy]])
- Connection pooling via PgBouncer
- Read replicas for heavy queries

## Relacionado

Pairs with [[cache-redis]] for query result caching.
The [[monitoring-setup]] includes pg_stat_statements for slow query detection.
