---
description: Opik tracing setup, @opik.track patterns, and OpenRouter AI client integration
globs: backend/**/ai_service*, backend/**/worker*, backend/**/observability/**
alwaysApply: false
---

# LLM Observability (Opik)

Opik (by Comet, open-source, Apache-2.0) traces every LLM interaction — prompts, responses, token costs, and hallucination scoring. Runs self-hosted alongside the stack; no external API key required for the platform.

## Why Opik alongside Prometheus?

| Concern                                                         | Tool                    |
| --------------------------------------------------------------- | ----------------------- |
| Request latency, error rates, container health                  | Prometheus + `/metrics` |
| LLM prompt/response logging, token costs, hallucination scoring | Opik                    |

They are orthogonal. Prometheus sees HTTP; Opik sees LLM reasoning.

## Infrastructure

Opik needs MySQL, ClickHouse, Redis, and MinIO. Run via a separate override file to avoid port conflicts:

```yaml
# opik/docker-compose.override.yml — merged via:
#   docker compose -f docker-compose.yml -f opik/docker-compose.override.yml up
```

Alternatively, use Comet's hosted cloud (`OPIK_API_KEY` in `.env`) during development.

## Python SDK Integration

Install in `backend/pyproject.toml`:

```toml
[project.dependencies]
opik = ">=1.10"
```

### Wrapping the AI client (once, in `ai_service.py`)

All three providers expose an OpenAI-compatible endpoint — the same `openai` SDK handles all of them. Provider is selected at startup via `AI_PROVIDER`.

```python
from opik.integrations.openai import track_openai
import openai
from app.config import settings

_PROVIDER_CONFIG = {
    # OpenRouter: routes to Qwen3 VL 30B (free) or any other hosted model
    "openrouter": {
        "api_key": settings.OPENROUTER_API_KEY,
        "base_url": "https://openrouter.ai/api/v1",
    },
    # Google AI Studio: Gemini 2.5 Flash via OpenAI-compatible endpoint
    "google": {
        "api_key": settings.GOOGLE_API_KEY,
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
    },
    # OpenAI direct: GPT-4o mini via official API
    "openai": {
        "api_key": settings.OPENAI_API_KEY,
        # base_url omitted — defaults to https://api.openai.com/v1
    },
}

_raw_client = openai.AsyncOpenAI(**_PROVIDER_CONFIG[settings.AI_PROVIDER])
client = track_openai(_raw_client)  # Every call auto-traced by Opik
```

Required env vars — set `AI_PROVIDER` and the matching key:

```env
# --- Pick one ---
AI_PROVIDER=openrouter
AI_MODEL=qwen/qwen3-next-80b-a3b-instruct:free:free   # Qwen3 VL 30B A3B Thinking (free tier)

# AI_PROVIDER=google
# AI_MODEL=gemini-2.5-flash            # Google AI Studio — Gemini 2.5 Flash

# AI_PROVIDER=openai
# AI_MODEL=gpt-4o-mini                 # OpenAI API — GPT-4o mini

# --- Keys (only the active provider's key is required at runtime) ---
OPENROUTER_API_KEY=sk-or-...
GOOGLE_API_KEY=AIza...
OPENAI_API_KEY=sk-...
```

Pass the model to every call — never hardcode it:

```python
response = await client.chat.completions.create(
    model=settings.AI_MODEL,
    messages=[...],
)
```

### Decorating service functions

```python
import opik

@opik.track
async def generate_recipe(prompt: str) -> dict: ...

@opik.track
async def parse_recipe_response(raw: str) -> dict: ...
```

Nested `@opik.track` calls create parent-child spans automatically.

### arq worker tasks

```python
# backend/app/worker.py
@opik.track
async def ai_recipe_generation_task(ctx, prompt: str):
    result = await generate_recipe(prompt)
    ...
```

## Rules

- **Wrap the AI client exactly once** in `ai_service.py` — not per-request.
- **Use `@opik.track`** on every function in the AI call chain (prompt build, retrieval, LLM call, parsing, post-processing).
- **Never log secrets in traces.** Do not pass passwords or tokens as tracked function args.
- **Set `OPIK_ENABLED=false`** in tests and CI to avoid flaky dependencies.
- **Project name must be `recipe-management`** — set via `OPIK_PROJECT_NAME=recipe-management` env var, never hardcoded.
- **Point SDK at the local instance** via `OPIK_BASE_URL=http://localhost:5174/api` (or `opik configure --use-local`). Omit for Comet hosted cloud.
- **Do NOT add Opik's Docker Compose into `docker-compose.yml`.** Use the override file.
- **Tag traces** with `user_id`, `recipe_id`, and `is_ai_generated` for dashboard filtering.
