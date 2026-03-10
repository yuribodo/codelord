---
tags: [security, pattern]
created: 2024-01-18
---

# Session Management

Hybrid approach: JWT for API auth, server-side sessions for web UI.

## Web Sessions

- Store session data in Redis (see [[cache-redis]])
- Session ID in httpOnly, secure cookie
- 30-minute idle timeout
- Absolute timeout: 8 hours

## API Sessions

- JWT-based (see [[auth-jwt]])
- No server-side state
- Refresh token rotation on each use

## Relacionado

Session invalidation must clear both JWT blocklist and Redis session.
The [[monitoring-setup]] tracks active session counts.
