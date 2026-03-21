---
description: WebSocket event format and real-time communication rules
globs: backend/**/websocket*, frontend/**/websocket*, frontend/**/*useWebSocket*
---

# WebSocket & Real-Time Rules

## Event Envelope (ALL messages use this format)

```json
{"event": "recipe_shared", "timestamp": "ISO8601", "payload": {}}
```

## Events

`recipe_shared`, `recipe_updated`, `recipe_deleted`, `share_revoked`, `ai_job_progress`, `ai_job_complete`, `connection_ack`

### `ai_job_progress` / `ai_job_complete` payload contract

```json
// ai_job_progress — fires repeatedly as the LLM generates tokens
{
  "event": "ai_job_progress",
  "timestamp": "ISO8601",
  "payload": {
    "job_id": "uuid",
    "partial_text": "Here is a recipe for lemon garlic chicken...",  // full accumulated text so far (not a delta)
    "progress_pct": 45   // 0–100; use for non-text jobs (image-to-recipe, URL import)
  }
}

// ai_job_complete — fires once when the job finishes
{
  "event": "ai_job_complete",
  "timestamp": "ISO8601",
  "payload": {
    "job_id": "uuid",
    "result": { /* RecipeCreate-shaped JSON for AI jobs; job-type-specific for others */ },
    "error": null   // set to an error string if the job failed
  }
}
```

- `partial_text` is the **full accumulated answer so far**, not a streaming delta. Frontend replaces previous partial text on each event — no diffing needed.
- For non-text jobs (image-to-recipe, URL import) use `progress_pct` only; `partial_text` is `null`.
- Failed jobs set `error` in `ai_job_complete` and `result` is `null`.

## Rules

- Fan-out via Redis Pub/Sub channel `channel:user:{uuid}`.
- **Never broadcast directly from the API handler.**
- JWT auth on WebSocket handshake.
- Auto-reconnect on the client side with exponential backoff + jitter.
- **Per-connection message rate limit:** 10 messages/minute per user, tracked in Redis under `ratelimit:ws:{user_uuid}` (TTL 60s). If exceeded, send an error event (`{"event": "error", "payload": {"code": "RATE_LIMITED", "retry_after": 60}}`) and drop the message — do NOT close the connection.
