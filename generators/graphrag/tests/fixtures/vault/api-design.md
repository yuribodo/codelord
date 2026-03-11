---
tags: [architecture, api, pattern]
created: 2024-01-10
---

# API Design Guidelines

RESTful API conventions used across all projects.

## Conventions

- Use plural nouns for resources: `/users`, `/orders`
- Versioning via URL prefix: `/v1/`
- Pagination via `?page=1&per_page=20`
- Consistent error format with error codes

## Middleware Stack

1. Rate limiter (see [[rate-limiting]])
2. Auth validator (see [[auth-jwt]])
3. Request logger (see [[logging-pattern]])
4. Route handler

## Relacionado

The [[validation-pattern]] applies to all incoming request bodies.
