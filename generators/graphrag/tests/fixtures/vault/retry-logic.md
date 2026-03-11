---
tags: [reliability, pattern]
created: 2024-02-08
---

# Retry Logic Pattern

Exponential backoff with jitter for transient failures.

## Algorithm

1. Initial delay: 1 second
2. Multiply by 2 each retry
3. Add random jitter (0-500ms)
4. Max retries: 3
5. Max delay: 30 seconds

## When to Retry

- Network timeouts
- 503 Service Unavailable
- 429 Too Many Requests (respect Retry-After)

## When NOT to Retry

- 4xx client errors (except 429)
- Validation failures
- Authentication failures

## Relacionado

Complements [[error-handling]] — retry before escalating to error boundary.
Rate limit responses from [[rate-limiting]] trigger retry with backoff.
