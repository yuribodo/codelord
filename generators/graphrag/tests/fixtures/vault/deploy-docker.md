---
tags: [infrastructure, deployment, technology]
created: 2024-02-10
---

# Docker Deployment Strategy

All services containerized with Docker. Multi-stage builds for production.

## Build Pattern

1. Stage 1: Install dependencies
2. Stage 2: Build application
3. Stage 3: Production image (minimal base)

## Compose for Local Dev

Docker Compose for local development with hot reload.
Production uses Kubernetes with Helm charts.

## Relacionado

Container health checks integrate with [[monitoring-setup]].
Database migrations run as init containers (see [[migration-strategy]]).
