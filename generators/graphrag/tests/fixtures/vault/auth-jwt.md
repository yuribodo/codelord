---
tags: [security, auth, pattern]
created: 2024-01-15
---

# JWT Authentication Pattern

Use JWT para autenticacao stateless entre services. Sempre valide o token
no API gateway antes de chegar nos servicos internos.

## Decisao

Escolhemos JWT em vez de sessions porque nosso sistema e distribuido.
Sessions precisariam de Redis compartilhado — JWT elimina esse acoplamento.

## Como usar

Assine com RS256 (assimetrico). Nunca HS256 em producao.
Expiracao: 15 minutos para access token, 7 dias para refresh.

## Relacionado

Esta decisao impacta diretamente [[rate-limiting]] e [[session-management]].
O [[api-design]] define onde o middleware de validacao fica.
