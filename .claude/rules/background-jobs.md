---
description: arq background job patterns
globs: backend/**/worker*, backend/**/task*, backend/**/job*
---

# Background Jobs (arq)

AI calls, embedding computation, and image processing go through arq.

## Pattern

1. API handler enqueues job → returns `202 Accepted` with `job_id`
2. Worker processes → publishes progress via Redis Pub/Sub
3. Client receives updates via WebSocket
4. Client can also poll `GET /jobs/{job_id}/status` as fallback

## Rules

- If the worker is down, jobs stay in Redis queue and process when it recovers.
- Embeddings use `alexdseo/RecipeBERT` locally in the worker container — no external API.
- AI calls use LLM API. Stream progress via WebSocket.
