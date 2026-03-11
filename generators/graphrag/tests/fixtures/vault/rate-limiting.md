---
tags: [security, performance, pattern]
created: 2024-01-25
---

# Rate Limiting

Token bucket algorithm at the API gateway level.

## Configuration

- Default: 100 requests/minute per API key
- Authenticated users: 500 requests/minute
- Burst allowance: 20 requests

## Implementation

Redis-based distributed rate limiter using MULTI/EXEC for atomicity.
Returns 429 with `Retry-After` header.

## Relacionado

Integrates with [[auth-jwt]] for per-user limits.
Uses [[cache-redis]] as the backing store for counters.
Logged via [[logging-pattern]] for abuse detection.
