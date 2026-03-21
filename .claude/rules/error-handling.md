---
description: Error handling patterns for backend API responses and frontend UI states
globs: backend/**/api/**, backend/**/services/**, frontend/**/hooks/**, frontend/**/pages/**, frontend/**/components/**
---

# Error Handling Rules

## Backend — HTTP Status Codes

Use proper HTTP status codes. **Never return 200 with an error body.**

| Status | When to use |
|--------|-------------|
| `400` | Validation failure, malformed request |
| `401` | Missing or invalid authentication |
| `403` | Authenticated but not authorized for this resource |
| `404` | Resource not found (or soft-deleted) |
| `409` | Conflict (duplicate email, already shared, etc.) |
| `422` | Pydantic validation error (auto-handled by FastAPI) |
| `429` | Rate limit exceeded — include `Retry-After` header |
| `500` | Unexpected server error — log full stack trace with `log_id` |
| `502/503` | Upstream dependency failure (AI API, Milvus down) |

## Backend — Error Response Schema

All error responses must use a consistent JSON envelope:

```python
class ErrorResponse(BaseModel):
    detail: str
    error_code: str | None = None  # machine-readable, e.g. "RECIPE_NOT_FOUND"
```

Raise errors via `HTTPException`:
```python
raise HTTPException(status_code=404, detail="Recipe not found")
```

Never catch exceptions silently. Always log with the correlation `log_id` before re-raising or returning an error.

## Backend — Service Layer

- Services raise domain exceptions; route handlers translate them to `HTTPException`.
- Wrap external calls (Redis, Milvus, OpenAI) in try/except with fallback behavior (see `graceful-degradation` rule).
- Always include timeout on external calls. Never let a hung dependency block the request indefinitely.

## Backend — Retries with Exponential Backoff

Use `tenacity` for retrying transient failures on external calls (Redis, Milvus, OpenAI). Never retry on client errors (4xx).

```python
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

@retry(
    retry=retry_if_exception_type((ConnectionError, TimeoutError)),
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=10),  # 1s → 2s → 4s (capped at 10s)
    reraise=True,
)
async def call_external_service(...):
    ...
```

### Retry Policy Per Service

| Service | Max attempts | Backoff | Retryable errors |
|---------|-------------|---------|------------------|
| Redis | 3 | 0.5s → 1s → 2s | `ConnectionError`, `TimeoutError` |
| Milvus | 3 | 1s → 2s → 4s | `ConnectionError`, `TimeoutError`, `GrpcError` |
| OpenAI API | 3 | 2s → 4s → 8s | `APIConnectionError`, `RateLimitError`, `APITimeoutError` |
| PostgreSQL | 2 | 0.5s → 1s | `OperationalError` (connection lost only) |

### Rules

- **Only retry transient errors** — connection failures, timeouts, 429s, 502/503. Never retry 400/401/403/404/409.
- **Always set a total timeout budget** so retries don't exceed the request deadline (e.g., 30s max for user-facing requests).
- **Log every retry attempt** at `WARNING` level with `log_id`, attempt number, and error type.
- **In arq workers**, use more generous retry policies (up to 5 attempts) since they are not user-blocking.
- **Add jitter** to avoid thundering herd — `tenacity` includes jitter by default with `wait_exponential`.

## Frontend — UI State Handling

**Every data-fetching component MUST handle all three states:**

1. **Loading** — show skeleton/spinner while fetching
2. **Error** — show user-friendly error message with retry option
3. **Empty** — show meaningful empty state (not a blank page)

```tsx
// ✅ Correct — all states handled
if (isLoading) return <Skeleton />;
if (error) return <ErrorMessage error={error} onRetry={refetch} />;
if (!data?.length) return <EmptyState message="No recipes yet" />;
return <RecipeList recipes={data} />;
```

## Frontend — API Error Handling

- Use React Query's `onError` / `isError` for server state errors.
- Show toast notifications for mutation failures (create, update, delete).
- On `401` responses, clear auth state and redirect to login.
- On `429` responses, show "Too many requests" with retry timing.
- Never swallow errors silently. Always surface feedback to the user.
