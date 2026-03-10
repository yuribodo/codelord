---
tags: [performance, cache, technology]
created: 2024-01-20
---

# Cache com Redis

Redis como cache L2 para dados de sessao e resultados de queries pesadas.

## Padrao

Cache-aside: aplicacao tenta Redis primeiro, se miss vai ao banco e popula o cache.
TTL padrao: 5 minutos. Dados criticos: sem cache.

## Relacionado

Usado em conjunto com [[auth-jwt]] para cachear validacoes de token.
Impacta o [[monitoring-setup]] — Redis precisa de metricas dedicadas.
