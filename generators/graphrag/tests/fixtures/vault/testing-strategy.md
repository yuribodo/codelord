---
description: Three-layer testing pyramid covering unit, integration, and e2e strategies
tags: [quality, testing, pattern]
created: 2024-02-15
---

# Testing Strategy

Three-layer testing pyramid: unit, integration, e2e.

## Unit Tests

- Test business logic in isolation
- Mock external dependencies
- Fast: full suite < 30 seconds

## Integration Tests

- Test database queries against real PostgreSQL (see [[db-postgres]])
- Test API endpoints with supertest
- Use test containers for isolation

## E2E Tests

- Critical user flows only
- Run in CI before deploy (see [[deploy-docker]])

## Relacionado

Error scenarios tested against [[error-handling]] patterns.
