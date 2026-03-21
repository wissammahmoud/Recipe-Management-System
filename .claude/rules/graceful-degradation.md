---
description: Fallback behavior when infrastructure services fail
globs: backend/**/services/**, backend/**/api/**
---

# Graceful Degradation

Never let an infrastructure failure crash the API. Wrap external calls in try/except with fallback behavior.

| If down | Behavior |
|---------|----------|
| Milvus | Fall back to PostgreSQL full-text search only. Log warning. |
| Redis | Bypass cache, serve from PG. Queue jobs synchronously. Log warning. |
| AI API | Return 503 on AI endpoints. All CRUD/search must still work. |
| Worker | Jobs stay in Redis queue. Process when worker recovers. |
| Embedding service (`EMBEDDING_BASE_URL`) | Recipe still saves. Set `embedding_status = failed`. Log warning. No Milvus upsert. Recipe is excluded from semantic search until re-queued. |
