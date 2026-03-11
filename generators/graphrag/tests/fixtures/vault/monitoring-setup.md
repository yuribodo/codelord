---
tags: [observability, infrastructure, technology]
created: 2024-02-25
---

# Monitoring Setup

Prometheus + Grafana stack for metrics, alerts, and dashboards.

## Key Metrics

- Request latency (p50, p95, p99)
- Error rate by endpoint
- Active connections (DB, Redis)
- Container resource usage

## Alerts

- Error rate > 5% for 5 minutes
- p99 latency > 2 seconds
- Redis memory > 80%
- Database connection pool exhausted

## Relacionado

Consumes structured logs from [[logging-pattern]].
Redis metrics from [[cache-redis]] instances.
Database metrics from [[db-postgres]] via pg_stat_statements.
Container metrics from [[deploy-docker]] health checks.
