---
tags: [meta, project]
created: 2024-01-01
---

# Project Overview

This vault contains architectural decisions, patterns, and technology choices
for a distributed web application platform.

## Core Principles

1. Stateless where possible (see [[auth-jwt]])
2. Cache aggressively (see [[cache-redis]])
3. Validate at boundaries (see [[validation-pattern]])
4. Monitor everything (see [[monitoring-setup]])
5. Test at every layer (see [[testing-strategy]])

## Technology Stack

- Runtime: Node.js + TypeScript
- Database: PostgreSQL (see [[db-postgres]])
- Cache: Redis (see [[cache-redis]])
- Deployment: Docker + Kubernetes (see [[deploy-docker]])

## Architecture

API-first design following [[api-design]] guidelines.
Resilience through [[retry-logic]] and [[error-handling]].
