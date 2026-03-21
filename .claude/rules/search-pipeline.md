---
description: Hybrid search pipeline with PostgreSQL and Milvus
globs: backend/**/search*, backend/**/vector/**
---

# Hybrid Search Pipeline

```
Query → [optional: HyDE LLM expand]
  → [parallel]
    ├── PostgreSQL: to_tsvector full-text → ranked results
    └── Milvus: embed(query_or_hyde_text) → ANN top-k → scored results
→ Reciprocal Rank Fusion (RRF) merge → deduplicate → return
```

- Never query Milvus synchronously in the request thread if it takes >200ms. Use cached results when available.
- Milvus uses HNSW index with **768-dim embeddings** (`alexdseo/RecipeBERT`).
- If Milvus is down, fall back to PostgreSQL full-text search only. Log warning.
- If `FEATURE_HYDE_SEARCH=true`, expand the query via LLM before embedding (see HyDE section below). Cache the HyDE vector under a **separate key** `hyde_vector:{sha256(query)}` (TTL 5 min) — the query text alone determines the hypothetical expansion, filters don't affect it. Cache the **final merged results** under `search:{sha256(query+filters)}` (TTL 5 min). If HyDE LLM call fails, silently fall back to direct `embed(query)`.

## HyDE (Hypothetical Document Embeddings)

Generate a hypothetical recipe snippet from the user's query, then embed *that* for Milvus ANN search. Improves recall for vague/conceptual queries like *"something warm and comforting for winter"* where keyword match fails.

```python
# backend/app/services/search_service.py

@opik.track
async def hyde_embed(query: str) -> list[float]:
    """Expand query to hypothetical recipe text, then embed. Falls back to direct embed on failure."""
    try:
        response = await ai_client.chat.completions.create(
            model=settings.AI_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are a recipe writer. Given a description, write a short 2–3 sentence "
                        "recipe summary (name, main ingredients, key technique). "
                        "Be specific and food-domain accurate."
                    ),
                },
                {"role": "user", "content": f"Write a recipe summary for: {query}"},
            ],
            max_tokens=100,
            timeout=8.0,
        )
        hypothetical_text = response.choices[0].message.content
    except Exception:
        logger.warning("HyDE LLM call failed — falling back to direct embed", query=query)
        hypothetical_text = query   # graceful fallback

    return await embed(hypothetical_text)
```

- HyDE is enabled via `FEATURE_HYDE_SEARCH=true` (default on).
- Toggle off via env var if LLM latency becomes a concern — direct embed is used instead.
- Full HyDE pattern documented in `.claude/rules/ai-features.md`.

## Embedding Service

RecipeBERT runs as a self-hosted HTTP service on `EMBEDDING_BASE_URL` (not inside the worker container). The worker calls it via HTTP — never loads the model in-process.

```python
# backend/app/vector/embeddings.py
import httpx
from app.config import settings

async def embed(text: str) -> list[float]:
    async with httpx.AsyncClient(timeout=10.0) as http:
        resp = await http.post(
            f"{settings.EMBEDDING_BASE_URL}/embed",
            json={"inputs": text},
        )
        resp.raise_for_status()
        return resp.json()  # list[float], len == 768
```

Required env var (set automatically via Docker Compose — do not override in `.env` for local dev):
```env
EMBEDDING_BASE_URL=http://embeddings:80   # internal Compose service name
```

The `embeddings` service runs `ghcr.io/huggingface/text-embeddings-inference:cpu-1.5` in Docker Compose — **no separate setup needed**. First boot downloads ~440MB of model weights into the `hf_cache` named volume; subsequent boots are instant.
