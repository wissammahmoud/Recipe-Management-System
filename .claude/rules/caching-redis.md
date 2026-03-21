---
description: Redis cache-aside pattern and key schema
globs: backend/**/cache/**, backend/**/redis*
---

# Redis Cache-Aside Pattern

```
READ:  Redis GET → hit? return : PG SELECT → Redis SET (TTL 15min) → return
WRITE: PG INSERT/UPDATE → Redis DEL key → (optional) Redis SET new value
```

## Key Schema (use these exact patterns)

- `recipe:{uuid}` — recipe detail (TTL: 15 min)
- `search:{sha256(query+filters)}` — final merged search results (TTL: 5 min)
- `hyde_vector:{sha256(query)}` — HyDE-expanded embedding vector for a query (TTL: 5 min); filters excluded because the hypothetical recipe text is query-only
- `session:{jti}` — JWT session (TTL: 24 hours)
- `user:{uuid}:recipes` — user recipe list (TTL: 10 min)
- `ratelimit:ai:{uuid}` — AI call counter (TTL: 24 hours, max 20/day)
- `ratelimit:auth:{ip}` — login attempts (5/min per IP)
- `ratelimit:reg:{ip}` — registration attempts (3/min per IP)
- `ratelimit:refresh:{user_id}` — refresh attempts (10/min per user)
- `ratelimit:api:{user_id}` — general API (60/min per user)
- `ratelimit:ws:{user_uuid}` — WebSocket message rate (TTL: 60 s, max 10 messages/min)

## Rate Limiting (slowapi)

| Endpoint group | Limit |
| -------------- | ----- |
| `POST /auth/login` | 5/minute per IP |
| `POST /auth/register` | 3/minute per IP |
| `POST /auth/refresh` | 10/minute per user |
| AI endpoints | 20/day per user |
| General API | 60/minute per user |
| WebSocket messages | 10/minute per user (enforced in the WebSocket hub) |

Rate limit responses return `429 Too Many Requests` with a `Retry-After` header.
