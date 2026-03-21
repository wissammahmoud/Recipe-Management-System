# Execution Log — Recipe Management System

> Running log of completed tasks. Each subagent appends a summary here.
> Future subagents reference this for context continuity.
First, here's a summary of the project's planing and phases:

42 tasks across 5 phases:

Phase	Tasks	Scope
Phase 1 (Tasks 1–12)	Infrastructure & Foundation	Docker Compose (all 9+ services), backend scaffold, SQLAlchemy models, Alembic, auth (JWT dual-token), recipe CRUD with RLS, Redis cache, Prometheus metrics, frontend scaffold, auth UI
Phase 2 (Tasks 13–21)	Search, Cache & Core UI	RecipeBERT embedding integration, Milvus vector store, arq worker, hybrid search (PG + Milvus + RRF), sharing backend, recipe fork, shadcn/21st.dev components, dashboard with tabs/grid, recipe detail/form pages
Phase 3 (Tasks 22–25)	WebSockets & Real-Time	WebSocket hub with JWT auth + Redis Pub/Sub, real-time event publishing (share/update/delete), frontend WS client with auto-reconnect, sharing UI
Phase 4 (Tasks 26–34)	AI Features	AI service + Opik tracing, recipe generation, text parsing, Recipe Q&A (RAG), HyDE search, image-to-recipe (vision LLM), URL import (JSON-LD + social via Supadata), Milvus centroid recommendations, all AI UI panels
Phase 5 (Tasks 35–42)	Polish & Hardening	slowapi rate limiting, graceful degradation, error handling + tenacity retries, loading/error/empty states, responsive design, Grafana dashboard, integration tests, final boot verification
---

## Task 1: Docker Compose & Service Orchestration
**Status:** Complete
**Files created:**
- `.gitignore` — standard ignores for Python, Node, env, IDE, OS, Docker volumes
- `docker-compose.yml` — full orchestration with 8 services (postgres, redis, milvus, embeddings, api, worker, frontend, prometheus) + optional grafana via monitoring profile
- `monitoring/prometheus.yml` — Prometheus scrape config targeting FastAPI `/metrics`
- `monitoring/grafana/provisioning/datasources/prometheus.yml` — Grafana datasource auto-provisioning
- `monitoring/grafana/provisioning/dashboards/dashboard.yml` — Grafana dashboard provider config
- `monitoring/grafana/dashboards/recipe-system.json` — 10-panel Grafana dashboard (HTTP rate, p95 latency, cache hit rate, cache hits/misses timeseries, WebSocket connections, task queue depth, AI API duration, AI errors, task processing duration, Milvus query duration)

**Key decisions:**
- Redis port is not exposed externally (only internal service communication) — keeps the attack surface minimal
- Milvus port 19530 is exposed for potential local debugging; healthcheck uses internal management port 9091
- `DATABASE_URL` is constructed inline in docker-compose.yml from `POSTGRES_USER`, `POSTGRES_PASSWORD`, and `POSTGRES_DB` env vars to avoid duplication
- Grafana is behind the `monitoring` profile — activate with `docker compose --profile monitoring up`
- All environment variables in api/worker use `${VAR:-default}` syntax with sensible defaults
- Named volumes used for all stateful data (pgdata, redisdata, milvusdata, imagedata, hf_cache)
- Embeddings service `start_period: 120s` accounts for first-boot model download (~440MB)

**Notes for future tasks:**
- `backend/Dockerfile` and `frontend/Dockerfile` do not exist yet — Task 2 (backend scaffolding) and a frontend task must create them before `docker compose up` will work
- The api service expects a health endpoint at `/health` — implement in backend `main.py`
- The worker service runs `arq app.worker.WorkerSettings` — `backend/app/worker.py` must define `WorkerSettings`
- Prometheus expects metrics at `api:8000/metrics` — integrate `prometheus-fastapi-instrumentator` in the backend
- Feature flag env vars are passed through via `env_file: .env` — the backend `Settings` class reads them directly

---

## Task 2: Backend Project Scaffolding
**Status:** Complete
**Files created:**
- `backend/Dockerfile` — Python 3.12-slim, installs system deps (gcc, libxml2, libjpeg, etc.), pip-installs from pyproject.toml, exposes port 8000, runs uvicorn
- `backend/pyproject.toml` — hatchling build system, all runtime dependencies (FastAPI, SQLAlchemy async, Redis, arq, Pydantic v2, prometheus, structlog, pymilvus, openai, opik, tenacity, slowapi, beautifulsoup4, lxml, pillow), dev deps (pytest, pytest-asyncio, httpx, pytest-cov, factory-boy)
- `backend/app/__init__.py` — empty package marker
- `backend/app/logging_config.py` — structlog configuration with contextvars, timestamps, log levels, exception formatting, console renderer
- `backend/app/config.py` — pydantic-settings `Settings` class with all env vars (DB, Redis, Milvus, JWT, CORS, AI provider, embeddings, Opik, 10 feature flags), `arq_redis_settings` property, module-level `settings` singleton
- `backend/app/main.py` — FastAPI app with lifespan (async engine, Redis, arq pool), CORS middleware, Prometheus instrumentator at `/metrics`, static files mount, `/health` endpoint returning `{"status": "ok", "version": ...}`

**Key decisions:**
- Structlog configuration is in a separate `logging_config.py` module, imported and called at module level in `main.py` before any logger usage
- arq pool creation is wrapped in try/except — if Redis is temporarily unavailable at startup, the app still boots (arq_redis is set to None) per graceful degradation rules
- Static files directory is created with `os.makedirs(exist_ok=True)` at import time to handle first boot
- API router inclusion is commented out as a placeholder — routes do not exist yet
- `Settings` defaults match docker-compose.yml environment variables (e.g., `DATABASE_URL` default uses `user:password@postgres:5432/recipes`)

**Notes for future tasks:**
- `backend/app/worker.py` with `WorkerSettings` class must be created before the worker container will start — it runs `arq app.worker.WorkerSettings`
- API routes should be created under `backend/app/api/routes/` and included via `app.include_router(api_router, prefix="/api/v1")` (uncomment in main.py)
- Dependency injection functions (`get_db`, `get_redis`, `get_current_user`, `get_arq_redis`) need to be created in `backend/app/api/deps.py` — they should pull from `request.app.state`
- SQLAlchemy ORM models need to be created in `backend/app/models/` — Alembic migrations depend on them
- Alembic must be initialized (`alembic init alembic`) and `env.py` overridden for async as specified in python-backend.md
- The static files mount uses hardcoded `/app/static` as the base directory (matches the Docker WORKDIR) — this is intentional since it only runs inside the container

---

## Task 3: SQLAlchemy ORM Models & Alembic Setup
**Status:** Complete
**Files created:**
- `backend/app/models/base.py` — `DeclarativeBase` with naming conventions for constraints (ix, uq, ck, fk, pk)
- `backend/app/models/user.py` — `User` model (UUID PK, email unique+indexed, password_hash, display_name, timestamps, recipes relationship)
- `backend/app/models/recipe.py` — `Recipe` model (UUID PK, user_id FK indexed, name, description, JSONB ingredients/instructions with server_default=[], cuisine_type indexed, prep_time indexed, difficulty, image_url, is_ai_generated, public_link_token unique, source_url, embedding_status with default "pending", soft-delete via deleted_at, relationships to user/tags/shares)
- `backend/app/models/tag.py` — `RecipeTag` model (UUID PK, user_id FK, recipe_id FK, tag string, UniqueConstraint on user_id+recipe_id+tag, recipe relationship)
- `backend/app/models/share.py` — `RecipeShare` model (UUID PK, recipe_id FK indexed, shared_by_user_id FK, shared_with_user_id FK, permission, timestamps, revoked_at nullable, partial index `idx_share_recipient` on shared_with_user_id WHERE revoked_at IS NULL, recipe relationship)
- `backend/app/models/__init__.py` — imports Base and all 4 models, exports via `__all__`
- `backend/alembic.ini` — Alembic config with script_location=alembic, no hardcoded sqlalchemy.url (overridden in env.py from Settings)
- `backend/alembic/env.py` — async Alembic env using `async_engine_from_config` + `NullPool`, imports all models via `app.models.Base`, sets sqlalchemy.url from `settings.DATABASE_URL`
- `backend/alembic/script.py.mako` — standard Alembic migration template
- `backend/alembic/versions/.gitkeep` — empty directory placeholder for migration files

**Key decisions:**
- All models use SQLAlchemy 2.0 declarative style with `Mapped` and `mapped_column` — no legacy `Column()` usage
- JSONB columns (ingredients, instructions) use `server_default="[]"` so PostgreSQL sets the default, not just Python
- `embedding_status` has both `default="pending"` (Python-side) and `server_default="pending"` (DB-side) for consistency
- Partial index on `recipe_shares` uses `text("revoked_at IS NULL")` for the `postgresql_where` parameter
- Naming convention on `MetaData` ensures consistent constraint names across all autogenerated migrations
- `search_vector` tsvector column is NOT in the ORM model — marked with a TODO comment; will be added in a manual migration with GIN index and trigger
- Relationships use `lazy="selectin"` for async compatibility — avoids lazy-loading issues with async sessions
- `User.recipes` back-populates `Recipe.user`, `Recipe.tags` back-populates `RecipeTag.recipe`, `Recipe.shares` back-populates `RecipeShare.recipe`

**Notes for future tasks:**
- Run `alembic revision --autogenerate -m "initial schema"` inside the api container to generate the first migration after DB is available
- Then run `alembic upgrade head` to apply the migration
- A manual migration is needed for the `search_vector` tsvector column with GIN index and update trigger on the recipes table
- `backend/app/worker.py` still needs to be created before the worker container can start
- Dependency injection (`get_db`, etc.) in `backend/app/api/deps.py` still needs to be created

---

## Task 4: FastAPI Dependency Injection
**Status:** Complete
**Files created:**
- `backend/app/api/__init__.py` — empty package marker
- `backend/app/api/deps.py` — dependency injection module with 5 dependency functions

**Dependency functions:**
- `get_db(request)` — async generator yielding an `AsyncSession` from `app.state.async_session`; session auto-closes via `async with`
- `get_redis(request)` — returns the `redis.asyncio.Redis` client from `app.state.redis`
- `get_arq_redis(request)` — returns the `ArqRedis` pool from `app.state.arq_redis` (may be `None` if Redis was down at startup)
- `get_current_user(request, credentials, db)` — validates JWT (sub + jti claims), checks session existence in Redis, loads User from DB; raises 401 on any failure
- `get_current_user_optional(request, db)` — same logic but returns `None` instead of raising 401 when no token is present; does NOT use `HTTPBearer` dependency so endpoints remain accessible without auth

**Key decisions:**
- `get_current_user` uses `HTTPBearer` dependency for automatic OpenAPI security scheme registration and mandatory auth enforcement
- `get_current_user_optional` manually parses the Authorization header to avoid making auth mandatory on the endpoint
- Redis session check (`session:{jti}`) is wrapped in `try/except RedisError` for graceful degradation — if Redis is down, JWT is still cryptographically valid so the request proceeds with a warning log
- `get_current_user_optional` opens its own DB session via `request.app.state.async_session()` since it cannot reuse the `get_db` generator session (it's a separate dependency path)
- All imports use `from __future__ import annotations` for forward reference support
- Uses `structlog` for warning logs consistent with the rest of the backend

**Notes for future tasks:**
- Route handlers should use `Depends(get_current_user)` for authenticated endpoints and `Depends(get_current_user_optional)` for mixed-auth endpoints (e.g., public recipe view)
- `backend/app/api/routes/` directory needs to be created with route modules (auth, recipes, search, share, ai)
- `backend/app/worker.py` still needs to be created before the worker container can start
- The `python-jose[cryptography]` package must be in `pyproject.toml` dependencies (verify it was included in Task 2)

---

## Task 5: Pydantic v2 Request/Response Schemas
**Status:** Complete
**Files created:**
- `backend/app/schemas/__init__.py` — re-exports all schema classes via `__all__`
- `backend/app/schemas/common.py` — `PaginationParams`, `PaginatedResponse[T]` (generic), `ErrorResponse`
- `backend/app/schemas/auth.py` — `RegisterRequest`, `LoginRequest`, `TokenResponse`, `RefreshResponse`
- `backend/app/schemas/user.py` — `UserResponse` (from_attributes), `UserSearchResult` (from_attributes)
- `backend/app/schemas/recipe.py` — `IngredientItem`, `InstructionStep`, `RecipeCreate`, `RecipeUpdate` (partial), `RecipeResponse` (from_attributes), `RecipeListItem` (from_attributes)
- `backend/app/schemas/share.py` — `ShareRequest`, `ShareResponse` (from_attributes), `PublicLinkResponse`
- `backend/app/schemas/ai.py` — `AIGenerateRequest`, `AIParseRequest`, `RecipeQARequest`, `ImportUrlRequest`, `JobResponse`, `JobStatusResponse`

**Files modified:**
- `backend/pyproject.toml` — added `email-validator>=2.0` to dependencies (required by Pydantic `EmailStr`)

**Key decisions:**
- All schemas use Python 3.12 union syntax (`str | None`) instead of `Optional[str]`
- All ORM-mapped response models use `model_config = {"from_attributes": True}` for SQLAlchemy compatibility
- `PaginatedResponse` is generic (`Generic[T]`) so it can wrap any response type
- `RecipeUpdate` has all fields optional for partial PATCH updates
- `RecipeResponse` and `RecipeListItem` include a `tags: list[str]` field with default `[]` — populated separately from RecipeTag queries, not directly from ORM
- Constrained string values (difficulty, permission) use `Literal` types
- All string fields have appropriate `min_length`/`max_length` constraints per security rules
- No schema uses `extra="allow"` — all are strict by default
- `ImportUrlRequest.url` is typed as `str` with length constraints; SSRF validation happens in the route handler

**Notes for future tasks:**
- Route handlers should import schemas from `app.schemas` (the `__init__.py` re-exports everything)
- `RecipeResponse.tags` must be populated by the service layer after querying RecipeTag — it is not auto-populated by SQLAlchemy
- `backend/app/worker.py` still needs to be created before the worker container can start
- API route modules need to be created under `backend/app/api/routes/`

---

## Task 6: Authentication Service & Route Handlers
**Status:** Complete
**Files created:**
- `backend/app/services/__init__.py` — empty package marker
- `backend/app/services/auth_service.py` — authentication service with bcrypt hashing, JWT creation/decoding, register, login, refresh, and logout functions
- `backend/app/api/routes/__init__.py` — API router aggregator, includes auth routes at `/auth` prefix
- `backend/app/api/routes/auth.py` — route handlers for POST /register, POST /login, POST /refresh, POST /logout, GET /me

**Files modified:**
- `backend/app/main.py` — replaced placeholder comment with actual import and inclusion of `api_router` at prefix `/api/v1`

**Key decisions:**
- Refresh token is set as an httpOnly cookie with `SameSite=Lax`, `path=/api/v1/auth`, and `secure=False` (for local dev; production should use True)
- Access token is returned in the JSON response body only (stored in memory on frontend via Zustand)
- Refresh token is NEVER returned in the response body — only via Set-Cookie header
- `register` returns 201; `login` returns 200; `logout` returns 204 (no body)
- Session tracking uses Redis key `session:{jti}` with 24h TTL — supports server-side revocation
- Logout does best-effort session revocation (catches exceptions) and always clears the cookie
- The `/me` endpoint is a simple authenticated GET that returns the current user profile
- `api_router` is imported after `app` creation in `main.py` to avoid circular imports
- Password hashing uses bcrypt via passlib with auto-salting (work factor 12 default)
- All token creation uses `datetime.now(timezone.utc)` for timezone-aware timestamps

**Endpoint summary:**
| Endpoint | Method | Auth | Response |
|---|---|---|---|
| `/api/v1/auth/register` | POST | None | 201 + TokenResponse + refresh cookie |
| `/api/v1/auth/login` | POST | None | 200 + TokenResponse + refresh cookie |
| `/api/v1/auth/refresh` | POST | Cookie | 200 + RefreshResponse |
| `/api/v1/auth/logout` | POST | Bearer | 204 + clear cookie |
| `/api/v1/auth/me` | GET | Bearer | 200 + UserResponse |

**Notes for future tasks:**
- Rate limiting for auth endpoints (5/min login, 3/min register, 10/min refresh) will be added in Task 35
- `backend/app/worker.py` still needs to be created before the worker container can start
- Recipe CRUD routes, search routes, share routes, and AI routes need to be added to `api/routes/__init__.py`

---

## Task 8: Redis Cache-Aside Service
**Status:** Complete
**Files created:**
- `backend/app/cache/__init__.py` — empty package marker
- `backend/app/cache/redis_cache.py` — Redis cache-aside implementation with graceful degradation

**Functions implemented:**
| Function | Key Pattern | TTL | Purpose |
|---|---|---|---|
| `get_recipe` / `set_recipe` / `invalidate_recipe` | `recipe:{uuid}` | 900s (15 min) | Recipe detail cache |
| `get_user_recipes` / `set_user_recipes` / `invalidate_user_recipes` | `user:{uuid}:recipes` | 600s (10 min) | User recipe list cache |
| `get_search` / `set_search` | `search:{sha256(query+filters)}` | 300s (5 min) | Search results cache |
| `get_hyde_vector` / `set_hyde_vector` | `hyde_vector:{sha256(query)}` | 300s (5 min) | HyDE embedding vector cache |
| `check_ai_rate_limit` / `increment_ai_rate_limit` | `ratelimit:ai:{uuid}` | 86400s (24 h) | AI daily call limit (max 20/day) |

**Key decisions:**
- All functions are standalone (not class-based) and take `redis: Redis` as the first parameter for easy dependency injection
- Every Redis operation is wrapped in try/except — on failure, returns None (cache miss) and logs a warning via structlog; the app never crashes due to Redis unavailability
- `check_ai_rate_limit` returns True (allow) on Redis failure — graceful degradation favors availability over strict rate enforcement
- `increment_ai_rate_limit` uses `redis.pipeline()` for atomic INCR + EXPIRE — prevents TTL from being lost if only one command succeeds
- `_search_cache_key` includes `json.dumps(filters, sort_keys=True)` for deterministic hashing; `_hyde_cache_key` uses query only (filters don't affect the hypothetical expansion)
- `json.dumps(data, default=str)` handles UUID and datetime serialization without custom encoders
- Prometheus metrics (redis_cache_hits_total / redis_cache_misses_total) noted with a TODO comment — will be wired in after Task 10 creates `app.metrics`

**Notes for future tasks:**
- Service layer functions (recipe_service, search_service) should call these cache functions around DB queries
- Route handlers should pass the `redis` dependency from `Depends(get_redis)` through to service functions
- After Task 10 (custom Prometheus metrics), wire `redis_cache_hits_total` and `redis_cache_misses_total` counters into the get functions
- `backend/app/worker.py` still needs to be created before the worker container can start

---

## Task 10: Custom Prometheus Metrics Module
**Status:** Complete
**Files created:**
- `backend/app/metrics.py` — custom Prometheus metrics definitions (8 total)

**Metrics defined:**

| Metric | Type | Labels | Purpose |
|---|---|---|---|
| `redis_cache_hits_total` | Counter | key_type | Redis cache hits (recipe, user_recipes, search, hyde_vector) |
| `redis_cache_misses_total` | Counter | key_type | Redis cache misses |
| `milvus_query_duration_seconds` | Histogram | — | Milvus ANN query latency (buckets: 0.01–2.0s) |
| `websocket_connections_active` | Gauge | — | Number of active WebSocket connections |
| `task_queue_depth` | Gauge | queue | Pending tasks in the queue (label: queue name) |
| `task_processing_duration_seconds` | Histogram | task_type | Time to process a background task (buckets: 0.1–120s) |
| `ai_api_call_duration_seconds` | Histogram | provider, model | AI API call latency (buckets: 0.5–30s) |
| `ai_api_errors_total` | Counter | provider, error_type | AI API errors (timeout, rate_limit, server_error, auth_error, etc.) |

**Key decisions:**
- All metrics are module-level definitions using `prometheus_client` Counter, Histogram, and Gauge
- Histograms include appropriately-sized buckets aligned with expected latencies (Redis ~1–100ms, Milvus ~10–2000ms, AI ~500–30000ms)
- Label names are consistent with observability.md (`key_type`, `task_type`, `provider`, `error_type`)
- Task type labels include: compute_embedding, ai_generation, ai_parse, recipe_qa, ai_image_to_recipe, ai_parse_url
- Error type labels include: timeout, rate_limit, server_error, auth_error, etc.
- Module is imported by cache, vector, websocket, worker, and ai_service modules to instrument their operations
- Metrics are automatically exported at `/metrics` via prometheus-fastapi-instrumentator already configured in main.py

**Notes for future tasks:**
- Cache module (cache/redis_cache.py) should call `redis_cache_hits.labels(key_type="...").inc()` and `redis_cache_misses.labels(key_type="...").inc()` in get_* functions
- Vector module (vector/milvus.py) should wrap Milvus calls with `milvus_query_duration.time()` context manager
- WebSocket hub (api/websocket.py) should increment `websocket_connections` on connect, decrement on disconnect
- Worker (worker.py) should measure task durations with `task_processing_duration.labels(task_type="...").observe(duration)`
- AI service (services/ai_service.py) should track LLM call duration and errors with `ai_api_call_duration` and `ai_api_errors`
- `task_queue_depth` can be updated asynchronously (e.g., during worker initialization or via a periodic task)
- `backend/app/worker.py` still needs to be created before the worker container can start

---

## Task 7: Recipe CRUD Service & Route Handlers
**Status:** Complete
**Files created:**
- `backend/app/services/recipe_service.py` — Recipe CRUD service with full RLS enforcement
- `backend/app/api/routes/recipes.py` — Recipe route handlers with cache-aside and arq integration

**Files modified:**
- `backend/app/api/routes/__init__.py` — added recipes router at `/recipes` prefix

**RLS helpers implemented:**
- `_require_owner(db, recipe_id, user_id)` — SELECT with owner + soft-delete check; raises 404. Used for delete, share-grant, public-link.
- `_require_access(db, recipe_id, user_id, require_edit)` — LEFT JOIN RecipeShare to check owner OR active share; returns (recipe, effective_permission). Raises 403 if require_edit and only view.
- `_get_recipe_tags(db, recipe_id, user_id)` — fetches per-user tag strings for a recipe.

**CRUD functions implemented:**
| Function | Description |
|---|---|
| `create` | Creates recipe with JSONB-converted ingredients/instructions, sets embedding_status="pending" |
| `get` | Uses _require_access, returns dict with tags |
| `list_user_recipes` | Paginated, optional tag filter via JOIN, returns (items, total) |
| `update` | Uses _require_access(require_edit=True), applies only set fields via exclude_unset, resets embedding_status on text changes |
| `delete` | Uses _require_owner, sets deleted_at (soft delete) |
| `get_public` | Fetches by public_link_token, no auth, no tags |
| `fork` | Uses _require_access(require_edit=False), copies content fields, prepends attribution, resets embedding_status |

**Route handlers implemented:**
| Endpoint | Method | Auth | Status | Notes |
|---|---|---|---|---|
| `/api/v1/recipes` | POST | Bearer | 201 | Creates recipe, invalidates user cache, enqueues embedding |
| `/api/v1/recipes` | GET | Bearer | 200 | Paginated list with ?tag= filter |
| `/api/v1/recipes/public/{token}` | GET | None | 200 | Public view (declared before /{recipe_id} to avoid path conflict) |
| `/api/v1/recipes/{recipe_id}` | GET | Bearer | 200 | Cache-aside: check Redis first, set on miss |
| `/api/v1/recipes/{recipe_id}` | PUT | Bearer | 200 | Updates, invalidates caches, re-enqueues embedding if text changed |
| `/api/v1/recipes/{recipe_id}` | DELETE | Bearer | 204 | Soft delete, invalidates caches |
| `/api/v1/recipes/{recipe_id}/fork` | POST | Bearer | 201 | Fork recipe, invalidates user cache, enqueues embedding |

**Key decisions:**
- Pydantic models (IngredientItem, InstructionStep) are converted to dicts via `model_dump()` before JSONB storage
- `RecipeUpdate` uses `model_dump(exclude_unset=True)` so only explicitly provided fields are applied
- arq enqueue calls are wrapped in try/except — if worker is down, recipe still saves
- `get_arq_redis` may return None; all arq calls check for None before enqueuing
- Public recipe route is declared before `/{recipe_id}` to prevent FastAPI path parameter conflict
- Fork fetches original owner's display_name for attribution string
- Cache-aside pattern on GET single recipe: Redis check -> DB fallback -> Redis set

**Notes for future tasks:**
- WebSocket event publishing (recipe_updated, recipe_deleted) will be added in Task 23
- Rate limiting for recipe endpoints will be added in Task 35
- `backend/app/worker.py` still needs to be created before the worker container can start
- Tag CRUD routes (POST/DELETE /recipes/{id}/tags) need a separate tags route module

---

## Task 9: Tag Service & Route Handlers
**Status:** Complete
**Files created:**
- `backend/app/services/tag_service.py` — tag service with toggle, get, and remove operations
- `backend/app/api/routes/tags.py` — tag route handlers (POST toggle, GET list, DELETE remove)

**Files modified:**
- `backend/app/api/routes/__init__.py` — added tags router (no prefix, since routes use `/recipes/{recipe_id}/tags` path)

**Functions implemented:**
| Function | Description |
|---|---|
| `tag_service.toggle_tag` | Toggles a tag on/off for a recipe. Uses `_require_access(require_edit=False)` so shared users can tag. Returns True if added, False if removed. |
| `tag_service.get_tags` | Returns list of tag strings for a user+recipe pair. |
| `tag_service.remove_tag` | Removes a specific tag. Uses `_require_access(require_edit=False)`. Raises 404 if tag not found. |

**Endpoint summary:**
| Endpoint | Method | Auth | Status | Notes |
|---|---|---|---|---|
| `/api/v1/recipes/{recipe_id}/tags` | POST | Bearer | 200 | Toggle tag, returns updated tag list + toggled tag + added boolean |
| `/api/v1/recipes/{recipe_id}/tags` | GET | Bearer | 200 | Returns list of tag strings for current user |
| `/api/v1/recipes/{recipe_id}/tags/{tag}` | DELETE | Bearer | 204 | Remove specific tag |

**Key decisions:**
- Tags router is included at root level (no prefix) since routes already include `/recipes/{recipe_id}/tags` path — avoids double-prefixing under `/recipes`
- `TagRequest` uses `Literal["favorite", "to_try", "made_before"]` for compile-time validation via Pydantic
- Service layer also validates against `VALID_TAGS` set as a defense-in-depth measure
- All tag operations use `_require_access(require_edit=False)` per security.md — shared users can tag recipes shared with them
- Tags are per-user: each user has their own tags on shared recipes

**Notes for future tasks:**
- `backend/app/worker.py` still needs to be created before the worker container can start
- Rate limiting for tag endpoints can be covered under the general API rate limit (60/min per user)

---

## Task 11: Frontend Project Scaffold (Vite + React 18 + TypeScript + Tailwind CSS)
**Status:** Complete
**Files created:**
- `frontend/package.json` — project manifest with React 18, React Router, TanStack Query, Zustand, axios, framer-motion, lucide-react, usehooks-ts, react-hook-form, zod, react-hot-toast, clsx, tailwind-merge, class-variance-authority; dev deps: Vite 6, TypeScript 5.6, Tailwind v4 with @tailwindcss/vite, Vitest, Testing Library, ESLint
- `frontend/tsconfig.json` — project references to tsconfig.app.json and tsconfig.node.json
- `frontend/tsconfig.app.json` — strict mode, ES2020 target, react-jsx, bundler moduleResolution, `@/*` path alias to `./src/*`, noUncheckedIndexedAccess enabled
- `frontend/tsconfig.node.json` — ES2022 target for vite.config.ts, strict mode
- `frontend/vite.config.ts` — React + Tailwind CSS v4 Vite plugins, `@/` path alias, dev server on 0.0.0.0:5173, proxy `/api` to `http://api:8000` and `/ws` to `ws://api:8000`
- `frontend/index.html` — HTML entry point with root div and module script entry
- `frontend/public/vite.svg` — placeholder favicon SVG
- `frontend/Dockerfile` — Node 20 Alpine, npm ci, exposes 5173, runs `npm run dev -- --host 0.0.0.0`
- `frontend/.dockerignore` — excludes node_modules, dist, .vite
- `frontend/src/main.tsx` — React 18 createRoot, BrowserRouter, QueryClientProvider (retry: 1, staleTime: 30s), react-hot-toast Toaster
- `frontend/src/index.css` — Tailwind v4 import (`@import "tailwindcss"`)
- `frontend/src/vite-env.d.ts` — Vite client type reference
- `frontend/src/App.tsx` — React Router Routes with ProtectedRoute wrapper (reads from authStore), 8 routes: login, register, public recipe view (unauthenticated), dashboard, create/edit/detail recipe, discover (all protected), catch-all redirect to /dashboard
- `frontend/src/api/config.ts` — single source of truth for VITE_API_BASE_URL and VITE_WS_BASE_URL env vars with localhost defaults
- `frontend/src/api/client.ts` — axios instance with baseURL `/api/v1`, withCredentials for cookies, request interceptor attaching Bearer token from authStore, response interceptor handling 401 with silent refresh retry then redirect to /login on failure
- `frontend/src/lib/utils.ts` — `cn()` utility combining clsx + tailwind-merge
- `frontend/src/store/authStore.ts` — Zustand store with user, accessToken, isAuthenticated state; setAuth, setToken, clearAuth actions
- `frontend/src/types/index.ts` — TypeScript interfaces: User, Ingredient, InstructionStep, Recipe, RecipeListItem, PaginatedResponse<T>, ShareInfo, WSEvent
- `frontend/src/pages/LoginPage.tsx` — placeholder
- `frontend/src/pages/RegisterPage.tsx` — placeholder
- `frontend/src/pages/Dashboard.tsx` — placeholder
- `frontend/src/pages/RecipeDetailPage.tsx` — placeholder
- `frontend/src/pages/CreateRecipePage.tsx` — placeholder
- `frontend/src/pages/EditRecipePage.tsx` — placeholder
- `frontend/src/pages/DiscoverPage.tsx` — placeholder
- `frontend/src/pages/PublicRecipeView.tsx` — placeholder

**Directories created (empty, ready for future tasks):**
- `frontend/src/components/ui/` — for 21st.dev + shadcn/ui components
- `frontend/src/hooks/` — for custom hooks (useWebSocket, useRecipes, useSearch, useAuth)

**Key decisions:**
- Tailwind CSS v4 setup uses `@tailwindcss/vite` plugin instead of PostCSS — no postcss.config.js or tailwind.config.js needed
- CSS uses `@import "tailwindcss"` (Tailwind v4 syntax, not legacy `@tailwind` directives)
- Vite proxy configuration routes `/api` and `/ws` to the backend service inside Docker Compose, enabling same-origin requests in dev mode
- Axios client uses Zustand's `getState()` (not hooks) in interceptors since interceptors run outside React component lifecycle
- Token refresh interceptor prevents infinite retry loops by marking requests with `_retry` flag
- All placeholder pages use consistent styling (min-h-screen, centered, gray-50 background) for immediate visual consistency
- Path alias `@/` is configured in both tsconfig.app.json (TypeScript) and vite.config.ts (bundler resolution)

**Notes for future tasks:**
- Task 12 should build the Login and Register pages with react-hook-form + zod validation wired to the auth API
- Task 13+ should install the 21st.dev UI components into `frontend/src/components/ui/`
- Custom hooks (useAuth, useRecipes, useSearch, useWebSocket) should be created in `frontend/src/hooks/`
- Additional Zustand stores (websocket, recipes/notifications) should be created in `frontend/src/store/`
- `backend/app/worker.py` still needs to be created before the worker container can start

---

## Task 12: Authentication Pages, Layout Components & Auth Hook
**Status:** Complete
**Files created:**
- `frontend/src/hooks/useAuth.ts` — React Query mutations and queries for auth flows (useLogin, useRegister, useLogout, useAuthCheck)
- `frontend/src/components/layout/AuthLayout.tsx` — Auth page wrapper using React Router Outlet; redirects authenticated users to /dashboard
- `frontend/src/components/layout/AppLayout.tsx` — Authenticated layout with top navbar, desktop/mobile nav, user dropdown menu, and content outlet

**Files modified:**
- `frontend/src/pages/LoginPage.tsx` — replaced placeholder with full login form: react-hook-form + zod validation (email format, password min 8 chars), password visibility toggle, loading state, error display, link to register
- `frontend/src/pages/RegisterPage.tsx` — replaced placeholder with full register form: display_name (1-100 chars), email (valid format), password (min 8 chars), all with zod validation, loading state, link to login
- `frontend/src/App.tsx` — integrated useAuthCheck for session restoration on load, loading spinner while checking, nested routes under AuthLayout (login/register) and AppLayout (protected pages), public recipe route outside both layouts

**Key decisions:**
- Auth pages use a dark slate gradient background with orange/amber accents (food app aesthetic) and glassmorphic card styling
- `useAuthCheck` attempts a token refresh on app load (when not already authenticated) to restore sessions; sets staleTime=Infinity so it runs only once
- `AuthLayout` redirects to /dashboard if already authenticated (prevents logged-in users from seeing login/register)
- `AppLayout` redirects to /login if not authenticated (replaces the old inline ProtectedRoute component)
- Both layouts use React Router v6 `<Outlet>` pattern for nested routing — cleaner than wrapping each route individually
- AppLayout navbar: sticky, backdrop-blur, responsive with hamburger menu on mobile, user avatar with initial letter, dropdown with profile info and sign out
- Login/Register forms use `@hookform/resolvers/zod` for type-safe validation tied to Pydantic backend constraints
- Error handling uses typed casting instead of `any` for axios errors
- Password fields include show/hide toggle button for UX
- All buttons show loading spinner (Loader2 from lucide-react) during mutation pending state

**Notes for future tasks:**
- Dashboard, RecipeDetail, CreateRecipe, EditRecipe, Discover, and PublicRecipeView pages are still placeholders — need to be built out
- The search bar in the navbar is not yet wired — will be added when the search components are built
- Custom hooks (useRecipes, useSearch, useWebSocket) still need to be created in `frontend/src/hooks/`
- `backend/app/worker.py` still needs to be created before the worker container can start

---

## Task 13: Embedding Service Client & Milvus Vector Store Integration
**Status:** Complete
**Files created:**
- `backend/app/vector/__init__.py` — empty package marker
- `backend/app/vector/embeddings.py` — RecipeBERT embedding service client via HuggingFace TEI
- `backend/app/vector/milvus_client.py` — Milvus vector store client for recipe embeddings

**Embedding client (`embeddings.py`):**
| Function | Description |
|---|---|
| `embed(text)` | Calls TEI at `EMBEDDING_BASE_URL/embed`, returns 768-dim float vector. Handles both `[[float, ...]]` and `[float, ...]` response formats. Retries 3x with exponential backoff on connection/timeout errors via tenacity. |
| `format_recipe_for_embedding(recipe)` | Formats recipe name, description, cuisine_type, and ingredient names into a single string for embedding. |

**Milvus client (`milvus_client.py`):**
| Function | Description |
|---|---|
| `connect()` | Connects to Milvus at `MILVUS_HOST:MILVUS_PORT`. Called once at startup. Retries 3x with exponential backoff. |
| `init_collection()` | Creates `recipe_text_embeddings` collection with HNSW index (M=16, efConstruction=256, COSINE metric) if it doesn't exist. Fields: id (INT64 PK), recipe_uuid (VARCHAR), embedding (FLOAT_VECTOR 768-dim), cuisine_type (VARCHAR). |
| `_get_collection()` | Returns the collection handle, initializing if needed. Graceful degradation on failure. |
| `_uuid_to_int64(uuid)` | Converts UUID to int64 PK via `struct.unpack(">q", uuid.bytes[:8])`. Deterministic; original UUID stored in recipe_uuid field. |
| `upsert_embedding(recipe_uuid, embedding, cuisine_type)` | Deletes existing entry then inserts new embedding. Returns bool success. |
| `delete_embedding(recipe_uuid)` | Removes embedding by PK. Returns bool success. |
| `search_similar(query_vector, top_k, cuisine_filter, exclude_uuids)` | ANN search with COSINE metric, ef=128. Optional cuisine_type filter and UUID exclusion. Tracks latency via `milvus_query_duration` histogram. Returns list of `{recipe_uuid, score, cuisine_type}`. |

**Key decisions:**
- All Milvus operations wrapped in try/except for graceful degradation — if Milvus is down, functions return empty results or False (never crash the API)
- Milvus functions are defined as `async` for consistency with the async codebase, even though pymilvus is synchronous
- `milvus_query_duration` histogram (from `app.metrics`) is observed on every `search_similar` call
- `connect()` uses tenacity retry for resilience during startup when Milvus may not be ready yet
- `search_similar` requests `top_k + len(exclude_uuids)` results to ensure enough remain after filtering
- TEI response format handling covers both nested `[[float, ...]]` and flat `[float, ...]` formats

**Notes for future tasks:**
- Search service should use `search_similar()` for the Milvus leg of hybrid search
- `main.py` lifespan should call `milvus_client.connect()` and `milvus_client.init_collection()` at startup

---

## Task 14: arq Background Worker
**Status:** Complete
**Files created:**
- `backend/app/worker.py` — arq worker module with embedding task, AI stubs, lifecycle hooks, and WorkerSettings

**Functions implemented:**
| Function | Description |
|---|---|
| `publish_event(redis, user_id, event, payload)` | Publishes JSON-envelope events to Redis Pub/Sub channel `channel:user:{user_id}` for WebSocket fan-out |
| `compute_embedding(ctx, recipe_id)` | Fully implemented: loads recipe, sets status to "processing", calls `format_recipe_for_embedding` + `embed()`, upserts into Milvus, sets "complete" or "failed" on error. Tracks duration via Prometheus histogram. |
| `ai_recipe_generation_task(ctx, prompt, user_id)` | Stub — logs, publishes `ai_job_complete` with "not yet implemented" error |
| `ai_parse_task(ctx, raw_text, user_id)` | Stub — same pattern |
| `recipe_qa_task(ctx, recipe_id, question, user_id)` | Stub — same pattern |
| `ai_image_to_recipe_task(ctx, job_id, user_id)` | Stub — same pattern |
| `ai_parse_url_task(ctx, url, user_id)` | Stub — same pattern |
| `startup(ctx)` | Creates async SQLAlchemy engine (pool_size=5), async_sessionmaker, Redis client, connects Milvus with graceful degradation |
| `shutdown(ctx)` | Disposes engine, closes Redis |

**WorkerSettings:** 6 functions, `max_jobs=10`, `job_timeout=120`, `keep_result=3600`, `retry_jobs=True`, `max_tries=3`

**Key decisions:**
- `compute_embedding` is fully implemented; AI tasks are stubs for Phase 4
- Startup connects Milvus with try/except so worker still boots if Milvus is down
- All tasks track duration via `task_processing_duration` Prometheus histogram
- `publish_event` uses standard WebSocket event envelope format `{event, timestamp, payload}`
- On embedding failure, rolls back DB and sets `embedding_status = "failed"` with inner try/except
- `@opik.track` decorators intentionally deferred to Phase 4 when ai_service is created

---

## Task 17-18: Sharing Service & Routes
**Status:** Complete
**Files created:**
- `backend/app/services/share_service.py` — sharing business logic with RLS enforcement
- `backend/app/api/routes/share.py` — share route handlers

**Files modified:**
- `backend/app/api/routes/__init__.py` — added share router

**Service functions:**
| Function | Description |
|---|---|
| `share_recipe(db, recipe_id, owner_id, email, permission)` | Verifies ownership via `_require_owner`, looks up recipient by email, prevents self-sharing, upserts (updates permission if active share exists) |
| `revoke_share(db, share_id, owner_id)` | JOINs RecipeShare with Recipe to verify ownership, sets `revoked_at` |
| `list_shares(db, recipe_id, owner_id)` | Owner-only listing of active (non-revoked) shares |
| `list_shared_with_me(db, user_id, page, page_size)` | Paginated query with explicit column selection, returns dicts with recipe fields + permission |
| `generate_public_link(db, recipe_id, owner_id)` | Owner-only, idempotent, gated by `FEATURE_PUBLIC_SHARING` |
| `revoke_public_link(db, recipe_id, owner_id)` | Owner-only, sets `public_link_token = None` |
| `search_users(db, query, current_user_id, limit)` | ILIKE search on email and display_name, excludes current user |

**Endpoint summary:**
| Endpoint | Method | Status | Description |
|---|---|---|---|
| `/api/v1/recipes/{id}/shares` | POST | 201 | Share recipe by email |
| `/api/v1/recipes/{id}/shares` | GET | 200 | List active shares (owner) |
| `/api/v1/shares/{id}` | DELETE | 204 | Revoke a share |
| `/api/v1/shared-with-me` | GET | 200 | Paginated shared recipes |
| `/api/v1/recipes/{id}/public-link` | POST | 200 | Generate public link |
| `/api/v1/recipes/{id}/public-link` | DELETE | 204 | Revoke public link |
| `/api/v1/users/search` | GET | 200 | User search autocomplete |

**Key decisions:**
- Share router uses no prefix since routes have mixed paths
- Existing active shares get permission updated instead of creating duplicates
- `list_shared_with_me` uses explicit column selection (no SELECT *)
- User search requires minimum 2 characters
- Public link feature gated by `FEATURE_PUBLIC_SHARING` flag