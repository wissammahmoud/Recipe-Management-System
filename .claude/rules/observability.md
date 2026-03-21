---
description: Prometheus metrics, logging, and observability rules
globs: backend/**/metrics*, monitoring/**
---

# Observability Rules

## Required Custom Prometheus Metrics (at `/metrics`)

- `http_request_duration_seconds` — histogram (method, endpoint, status)
- `redis_cache_hits_total` / `redis_cache_misses_total` — counter
- `milvus_query_duration_seconds` — histogram
- `websocket_connections_active` — gauge
- `task_queue_depth` — gauge (queue name)
- `task_processing_duration_seconds` — histogram (task type)
- `ai_api_call_duration_seconds` — histogram (provider, model)
- `ai_api_errors_total` — counter (provider, error type)

## Logging

- **Correlation IDs**: Every request generates a unique `log_id` (UUID), propagated through all nested calls and included in every log entry.
- **Context**: Logs include `log_id`, timestamp, function name, and relevant input metadata (no PII).
- **Timing**: Critical paths log `duration_ms`.
- **Levels**: `INFO` for lifecycle events, `DEBUG` for state/perf, `ERROR` with full stack trace + `log_id`.
- No `console.log` in production (frontend). Use structured logging (Python: `structlog` or `logging`).

## Performance & Complexity

- Analyze time complexity `O(n)` for every new function or significant logic change.
- Prioritize `O(1)`, `O(log n)`, or `O(n)` solutions; justify `O(n^2)` or higher.
