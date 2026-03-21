# CLAUDE.md — Recipe Management System

> This file is the AI development contract. Claude reads it at the start of every session.
> For full product spec, see `PRD_Recipe_Management_System.md`
> Topic-specific rules are in `.claude/rules/` and loaded contextually by file path.

## Project Identity

Recipe Management System — a production-grade, multi-user modern recipe platform with AI features, intuitive user experience real-time WebSockets, vector search, smart caching, and deep observability. This is an **interview assessment** that must look like an engineering masterpiece, not just a simple prototype.

**IMPORTANT:** Every code change must leave the system bootable via `docker compose up`. If it doesn't boot, it doesn't ship.

## Stack (Non-Negotiable)

| Layer             | Technology                                                                                 | Notes                                                                                                                                                                                                    |
| ----------------- | ------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Frontend          | Vite + React 18 + TypeScript + Tailwind CSS                                                | SPA, no SSR. All components are functional with hooks.                                                                                                                                                   |
| Backend           | FastAPI (Python 3.12, async)                                                               | Async everywhere. Pydantic v2 models on every endpoint.                                                                                                                                                  |
| ORM               | SQLAlchemy 2.0 (async) + Alembic                                                           | Use `AsyncSession`. Never use sync engine.                                                                                                                                                               |
| Database          | PostgreSQL 16                                                                              | Full-text search via `tsvector`/GIN. JSONB for ingredients/instructions.                                                                                                                                 |
| Cache + Queue     | Redis 7                                                                                    | Cache-aside reads, `arq` for async jobs, Pub/Sub for WebSocket fan-out.                                                                                                                                  |
| Vector DB         | Milvus 2.4 Standalone                                                                      | HNSW index. 768-dim embeddings (RecipeBERT).                                                                                                                                                             |
| Embeddings        | `alexdseo/RecipeBERT` via HuggingFace TEI (`embeddings` Docker Compose service, port 8080) | 768-dim, food-domain fine-tuned. `EMBEDDING_BASE_URL=http://embeddings:80` (internal). First boot downloads ~440MB model weights.                                                                        |
| AI                | OpenRouter · Google AI Studio · OpenAI (all OpenAI-compatible)                             | `AI_PROVIDER` selects provider: `openrouter` → `qwen/qwen3-next-80b-a3b-instruct:free:free` · `google` → `gemini-2.5-flash` · `openai` → `gpt-4o-mini`. Recipe generation + parsing via arq + WebSocket. |
| Real-time         | FastAPI WebSocket + Redis Pub/Sub                                                          | JWT auth on handshake. Auto-reconnect on client.                                                                                                                                                         |
| Observability     | Prometheus + `prometheus-fastapi-instrumentator`                                           | Custom metrics at `/metrics`. Optional Grafana via `--profile monitoring`.                                                                                                                               |
| Orchestration     | Docker Compose v2                                                                          | All services. Health checks on every container. Named volumes for persistence.                                                                                                                           |
| LLM Observability | Opik (self-hosted)                                                                         | Traces every LLM call + arq AI task. Dashboard at `localhost:5174`.                                                                                                                                      |

**YOU MUST NOT** introduce Next.js, Express, Celery, Flask, pgvector, Elasticsearch, or Kubernetes. Stay on-stack.

## Repository Structure

```
recipe-management/
├── CLAUDE.md                    # ← you are here
├── docker-compose.yml
├── .env.example
├── docs/
│   └── PRD.md
├── backend/
│   ├── Dockerfile
│   ├── pyproject.toml
│   ├── alembic/                 # migrations
│   ├── app/
│   │   ├── main.py              # FastAPI app factory
│   │   ├── config.py            # pydantic-settings BaseSettings
│   │   ├── models/              # SQLAlchemy ORM models
│   │   ├── schemas/             # Pydantic request/response models
│   │   ├── observability/       # Opik tracing setup + decorators
│   │   ├── api/
│   │   │   ├── routes/          # one file per resource (recipes, auth, search, share, ai)
│   │   │   ├── deps.py          # dependency injection (get_db, get_current_user, get_redis)
│   │   │   └── websocket.py     # WebSocket hub
│   │   ├── services/            # business logic (recipe_service, search_service, ai_service)
│   │   ├── cache/               # Redis cache-aside logic
│   │   ├── vector/              # Milvus client + embedding helpers
│   │   ├── worker.py            # arq worker settings + task definitions
│   │   └── metrics.py           # custom Prometheus counters/histograms
│   └── tests/
├── frontend/
│   ├── Dockerfile
│   ├── package.json
│   ├── vite.config.ts
│   ├── tailwind.config.js
│   ├── src/
│   │   ├── main.tsx
│   │   ├── App.tsx
│   │   ├── api/                 # axios/fetch client, typed API calls
│   │   ├── hooks/               # useWebSocket, useRecipes, useSearch, useAuth
│   │   ├── components/          # reusable UI (RecipeCard, SearchBar, TagChip, etc.)
│   │   ├── pages/               # Dashboard, RecipeDetail, CreateRecipe, SharedWithMe, Discover
│   │   ├── store/               # Zustand stores (auth, recipes, websocket)
│   │   └── types/               # shared TypeScript interfaces
│   └── tests/
└── monitoring/
    ├── prometheus.yml
    └── grafana/                 # optional dashboards + provisioning
├── opik/
│   └── docker-compose.override.yml   # Opik services (separate compose file merged at boot)
```

**IMPORTANT:** Respect this structure. Do not flatten `routes/` into a single file. Do not put business logic in route handlers — delegate to `services/`.

## Data Model Quick Reference

```
User(id: UUID, email, password_hash, display_name, created_at, updated_at)
Recipe(id: UUID, user_id: FK, name, description, ingredients: JSONB, instructions: JSONB,
       cuisine_type, prep_time_minutes, cook_time_minutes, servings, difficulty: enum,
       image_url, is_ai_generated: bool, public_link_token: UUID?, source_url: str?,
       embedding_status: enum[pending|processing|complete|failed],
       created_at, updated_at, deleted_at?)
RecipeTag(user_id: FK, recipe_id: FK, tag: enum[favorite|to_try|made_before]) UNIQUE
RecipeShare(id: UUID, recipe_id: FK, shared_by_user_id: FK, shared_with_user_id: FK,
            permission: enum[view|edit], created_at, revoked_at?)
```

Soft-delete recipes (`deleted_at`). Partial index on shares (`WHERE revoked_at IS NULL`).

## General Rules (Both Frontend & Backend)

- No hardcoded URLs, secrets, or ports. Everything from environment variables.
- No `console.log` in production code. Use structured logging.
- Every file has a single responsibility. If a file exceeds ~200 lines, split it.
- Do NOT store secrets in code or Docker images. Use `.env` + `docker-compose.yml` `env_file`.
- Ensure the project environment is clean, free of boilerplate clutter, and ready for immediate development.
- All env vars are documented and templated in `.env.example` at the project root.

## UI Component Library (21st.dev + shadcn/ui)

Five pre-selected components cover the core UI patterns. All live in `frontend/src/components/ui/`. Shared deps: `framer-motion`, `lucide-react`, `usehooks-ts`. Full install URLs and wiring patterns → `typescript-frontend.md`.

| Role                              | Component slug                | File                                 | PRD          |
| --------------------------------- | ----------------------------- | ------------------------------------ | ------------ |
| Always-visible search bar         | `animated-glowing-search-bar` | `ui/animated-glowing-search-bar.tsx` | FR-7/8       |
| Recipe grid (hover spotlight)     | `focus-cards`                 | `ui/focus-cards.tsx`                 | FR-4, Flow 4 |
| Ingredients / Instructions / Tips | `interactive-accordion`       | `ui/interactive-accordion.tsx`       | FR-1/2       |
| Tag chips + ingredient filters    | `input-with-tags`             | `ui/input-with-tags.tsx`             | FR-5/6/8     |
| Dashboard tabs                    | `expandable-tabs`             | `ui/expandable-tabs.tsx`             | Dashboard IA |

## Feature Flags

Check flags from `settings` in the **service layer**, not in routes. Complete `Settings` class (all env vars, `arq_redis_settings` property) → `python-backend.md`.

| Flag                      | Default | Controls                                     |
| ------------------------- | ------- | -------------------------------------------- |
| `FEATURE_AI_GENERATION`   | `true`  | AI recipe generation + text parsing          |
| `FEATURE_PUBLIC_SHARING`  | `true`  | Public link generation                       |
| `FEATURE_RECOMMENDATIONS` | `true`  | Milvus centroid recommendations              |
| `FEATURE_MILVUS_SEARCH`   | `true`  | Vector search (falls back to PG-only if off) |
| `FEATURE_HYDE_SEARCH`     | `true`  | LLM query expansion before embedding         |
| `FEATURE_RECIPE_QA`       | `true`  | RAG chatbot grounded in single recipe        |
| `FEATURE_IMAGE_TO_RECIPE` | `true`  | Vision LLM extracts recipe from photo        |
| `FEATURE_URL_IMPORT`      | `true`  | URL → structured recipe (JSON-LD + LLM)      |
| `FEATURE_SOCIAL_IMPORT`   | `true`  | Instagram/TikTok via Supadata API            |
| `FEATURE_IMAGE_SEARCH`    | `false` | Stretch: CLIP visual similarity search       |

## Security

> Rate limiting, input validation (server + client), and role-level security rules are in `.claude/rules/security.md`.

## LLM Observability (Opik)

> Opik setup, SDK integration, `@opik.track` patterns, and tracing rules are in `.claude/rules/llm-observability.md`.
> Dashboard: `http://localhost:5174` — start with `cd opik && ./opik.sh`.

## Useful Bash Commands

```bash
docker compose up --build                                          # Boot everything
docker compose --profile monitoring up --build                     # Boot with Grafana
docker compose exec api pytest -xvs                                # Backend tests
docker compose exec frontend npm test                              # Frontend tests
docker compose exec api alembic revision --autogenerate -m "desc"  # Create migration
docker compose exec api alembic upgrade head                       # Apply migrations
curl http://localhost:8000/health                                   # Health check
docker compose up --build --no-deps api                            # Rebuild single service
docker compose down -v && docker compose up --build                # Nuke and rebuild
# Opik (LLM observability)
cd opik && ./opik.sh                                               # Start Opik platform
opik configure --use-local                                         # Point SDK at local
open http://localhost:5174                                          # Opik dashboard (frontend is :5173)
```

## Additional Context

- Topic-specific rules in `.claude/rules/` are loaded automatically by file path globs:
  - `security.md` — rate limiting, input validation, role-level security
  - `llm-observability.md` — Opik tracing, `@opik.track`, arq worker tracing
  - `authentication.md`, `caching-redis.md`, `api-patterns.md`, `error-handling.md`
  - `python-backend.md`, `typescript-frontend.md`, `websocket-realtime.md`
  - `background-jobs.md`, `search-pipeline.md`, `observability.md`, `testing.md`, `git-conventions.md`, `graceful-degradation.md`
  - `ai-features.md` — Recipe Q&A, HyDE search, image-to-recipe, URL import patterns
- Skills: `@skills/debugger`, `@skills/frontend-design`, `@skills/performance-audit`, `@skills/ux-audit`, `@skills/skill-creator`
- For full product requirements, see `@PRD_Recipe_Management_System.md`

## Don'ts — Hard Rules

- **DO NOT** over-engineer solutions
- **DO NOT** use synchronous ORM calls. Everything is async.
- **DO NOT** store secrets in code or Docker image. Use `.env` + `docker-compose.yml` `env_file`.
- **DO NOT** return 200 for errors. Use proper HTTP status codes.
- **DO NOT** skip Pydantic validation. No raw dict responses.
- **DO NOT** call Milvus or AI APIs from the request thread without a timeout.
- **DO NOT** use `SELECT *`. Explicitly select needed columns.
- **DO NOT** commit `.env`, `__pycache__`, `node_modules`, or `dist/`.
- **DO NOT** write frontend components >300 lines. Split them.
- **DO NOT** add Kubernetes, Helm, or managed cloud services. Docker Compose only.
- **DO NOT** log PII or secrets in Opik traces. Sanitize `user_id` to UUID only.
