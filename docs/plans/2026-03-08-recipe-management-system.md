# Recipe Management System — Full Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Build a production-grade, multi-user AI-driven Recipe Management System with real-time WebSockets, hybrid search (PostgreSQL + Milvus), smart Redis caching, background job processing, and deep observability — all orchestrated via Docker Compose.

**Architecture:** A containerized microservice-style monolith. FastAPI async backend serves REST + WebSocket. Vite/React SPA frontend. PostgreSQL for relational data with full-text search. Redis for caching, job queues (arq), sessions, and Pub/Sub. Milvus for vector similarity search with RecipeBERT embeddings. Prometheus + optional Grafana for observability. Opik for LLM tracing. All services boot via `docker compose up`.

**Tech Stack:** FastAPI (Python 3.12 async), SQLAlchemy 2.0 async + Alembic, PostgreSQL 16, Redis 7, Milvus 2.4, arq, Vite + React 18 + TypeScript + Tailwind CSS + shadcn/ui, Prometheus, Opik, Docker Compose v2, RecipeBERT (HuggingFace TEI), OpenAI-compatible LLM SDK (OpenRouter/Google/OpenAI).

---

## Phase 1: Infrastructure & Core Foundation (Tasks 1–12)

**Gate:** `docker compose up` boots all services; health checks pass; API returns 200 on `/health`; frontend shows a landing page.

---

### Task 1: Docker Compose & Service Orchestration

**Files:**
- Create: `docker-compose.yml`
- Create: `monitoring/prometheus.yml`
- Create: `monitoring/grafana/provisioning/datasources/prometheus.yml`
- Create: `monitoring/grafana/provisioning/dashboards/dashboard.yml`
- Create: `monitoring/grafana/dashboards/recipe-system.json`
- Create: `.gitignore`
- Create: `.dockerignore`

**Step 1: Create `.gitignore`**

```gitignore
# Python
__pycache__/
*.pyc
*.pyo
.venv/
*.egg-info/

# Node
node_modules/
dist/
.vite/

# Environment
.env

# IDE
.idea/
.vscode/
*.swp

# OS
.DS_Store
Thumbs.db

# Docker volumes (local dev)
pgdata/
redisdata/
milvusdata/
```

**Step 2: Create `.dockerignore`**

```dockerignore
.git
.env
node_modules
__pycache__
.venv
dist
.claude
docs
```

**Step 3: Create `docker-compose.yml`**

Full Docker Compose with all services: `frontend`, `api`, `worker`, `postgres`, `redis`, `milvus`, `embeddings`, `prometheus`, `grafana` (monitoring profile). Every service has a `healthcheck`. Named volumes for persistence. Environment variables from `.env`. Reference the exact config from PRD §13 and CLAUDE.md.

Key details:
- `postgres:16-alpine` with `pg_isready` healthcheck
- `redis:7-alpine` with `redis-cli ping` healthcheck
- `milvusdb/milvus:v2.4-latest` standalone with `/healthz` healthcheck and 30s `start_period`
- `ghcr.io/huggingface/text-embeddings-inference:cpu-1.5` with `--model-id alexdseo/RecipeBERT --port 80`, 120s `start_period`
- `api` and `worker` share the same `./backend` build context
- `worker` command: `arq app.worker.WorkerSettings`
- `frontend` build from `./frontend`
- `prometheus` with `--storage.tsdb.retention.time=7d`
- `grafana` under `profiles: ["monitoring"]`
- Volumes: `pgdata`, `redisdata`, `milvusdata`, `imagedata`, `hf_cache`

**Step 4: Create `monitoring/prometheus.yml`**

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: "fastapi"
    static_configs:
      - targets: ["api:8000"]
    metrics_path: /metrics
```

**Step 5: Create basic Grafana provisioning files**

- `monitoring/grafana/provisioning/datasources/prometheus.yml` — auto-provision Prometheus datasource
- `monitoring/grafana/provisioning/dashboards/dashboard.yml` — point to dashboard JSON directory
- `monitoring/grafana/dashboards/recipe-system.json` — placeholder dashboard with panels for HTTP request duration, cache hits/misses, WebSocket connections, AI call duration

**Step 6: Commit**

```bash
git init
git add docker-compose.yml monitoring/ .gitignore .dockerignore .env.example
git commit -m "feat: add Docker Compose orchestration with all services and monitoring"
```

---

### Task 2: Backend Project Scaffolding

**Files:**
- Create: `backend/Dockerfile`
- Create: `backend/pyproject.toml`
- Create: `backend/app/__init__.py`
- Create: `backend/app/main.py`
- Create: `backend/app/config.py`

**Step 1: Create `backend/pyproject.toml`**

```toml
[project]
name = "recipe-management-api"
version = "1.0.0"
requires-python = ">=3.12"
dependencies = [
    "fastapi>=0.115",
    "uvicorn[standard]>=0.34",
    "sqlalchemy[asyncio]>=2.0",
    "asyncpg>=0.30",
    "alembic>=1.14",
    "pydantic>=2.0",
    "pydantic-settings>=2.0",
    "redis>=5.0",
    "arq>=0.26",
    "python-jose[cryptography]>=3.3",
    "passlib[bcrypt]>=1.7",
    "python-multipart>=0.0.9",
    "httpx>=0.27",
    "prometheus-fastapi-instrumentator>=7.0",
    "structlog>=24.0",
    "pymilvus>=2.4",
    "openai>=1.0",
    "opik>=1.10",
    "tenacity>=9.0",
    "slowapi>=0.1",
    "beautifulsoup4>=4.12",
    "lxml>=5.0",
    "pillow>=10.0",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.0",
    "pytest-asyncio>=0.24",
    "httpx>=0.27",
    "pytest-cov>=5.0",
    "factory-boy>=3.3",
]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"
```

**Step 2: Create `backend/Dockerfile`**

```dockerfile
FROM python:3.12-slim

WORKDIR /app

# Install system deps for lxml and Pillow
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc libxml2-dev libxslt1-dev libjpeg62-turbo-dev zlib1g-dev curl \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml .
RUN pip install --no-cache-dir .

COPY . .

# Create static images directory
RUN mkdir -p /app/static/images

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

**Step 3: Create `backend/app/config.py`**

Full `Settings` class from `.claude/rules/python-backend.md`:
- All env vars with defaults
- `arq_redis_settings` property
- All feature flags
- Provider configs (AI_PROVIDER, AI_MODEL, keys)
- Module-level `settings = Settings()`

**Step 4: Create `backend/app/main.py`**

FastAPI application factory with:
- CORS middleware (origin from `settings.FRONTEND_URL`)
- Prometheus instrumentator setup
- `/health` endpoint returning `{"status": "ok", "version": settings.APP_VERSION}`
- Lifespan context manager for startup/shutdown (Redis pool, arq pool)
- Static files mount at `/static`

**Step 5: Create `backend/app/__init__.py`** (empty)

**Step 6: Commit**

```bash
git add backend/
git commit -m "feat: scaffold FastAPI backend with config, Dockerfile, and dependencies"
```

---

### Task 3: Database Models & Alembic Setup

**Files:**
- Create: `backend/app/models/__init__.py`
- Create: `backend/app/models/base.py`
- Create: `backend/app/models/user.py`
- Create: `backend/app/models/recipe.py`
- Create: `backend/app/models/share.py`
- Create: `backend/app/models/tag.py`
- Create: `backend/alembic.ini`
- Create: `backend/alembic/env.py`
- Create: `backend/alembic/script.py.mako`
- Create: `backend/alembic/versions/` (directory)

**Step 1: Create `backend/app/models/base.py`**

```python
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy import MetaData

# Consistent naming convention for constraints
convention = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}

class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=convention)
```

**Step 2: Create SQLAlchemy models**

`user.py` — `User` model: id (UUID, default uuid4), email (unique, indexed), password_hash, display_name, created_at, updated_at.

`recipe.py` — `Recipe` model: id (UUID), user_id (FK→User, indexed), name, description, ingredients (JSONB), instructions (JSONB), cuisine_type (indexed), prep_time_minutes (indexed), cook_time_minutes, servings, difficulty (Enum: easy/medium/hard), image_url (nullable), is_ai_generated (default False), public_link_token (UUID, nullable, unique), source_url (nullable), embedding_status (Enum: pending/processing/complete/failed, default pending), created_at, updated_at, deleted_at (nullable for soft delete). Include `search_vector` column (tsvector, generated).

`tag.py` — `RecipeTag` model: user_id (FK→User), recipe_id (FK→Recipe), tag (Enum: favorite/to_try/made_before). Unique constraint on (user_id, recipe_id, tag).

`share.py` — `RecipeShare` model: id (UUID), recipe_id (FK→Recipe, indexed), shared_by_user_id (FK→User), shared_with_user_id (FK→User, indexed), permission (Enum: view/edit), created_at, revoked_at (nullable). Partial index on (shared_with_user_id) WHERE revoked_at IS NULL.

`__init__.py` — import all models so Alembic autogenerate can see them. Export `Base`.

**Step 3: Set up Alembic**

`alembic.ini`:
- `sqlalchemy.url` pointing to `%(DATABASE_URL)s` (overridden in env.py)
- `script_location = alembic`

`alembic/env.py`:
- Async engine setup using `async_engine_from_config`
- Import `Base` metadata from `app.models`
- Import `settings` for `DATABASE_URL`
- Override `sqlalchemy.url` with `settings.DATABASE_URL`

`alembic/script.py.mako` — standard template.

**Step 4: Generate initial migration**

This will be run inside the container:
```bash
docker compose exec api alembic revision --autogenerate -m "initial schema"
```

**Step 5: Commit**

```bash
git add backend/app/models/ backend/alembic.ini backend/alembic/
git commit -m "feat: add SQLAlchemy models and Alembic migration setup"
```

---

### Task 4: Database Session & Dependency Injection

**Files:**
- Create: `backend/app/api/__init__.py`
- Create: `backend/app/api/deps.py`

**Step 1: Create `backend/app/api/deps.py`**

Dependency providers:
- `get_db()` — async generator yielding `AsyncSession` from `async_sessionmaker`
- `get_redis()` — returns the Redis client from `app.state.redis`
- `get_arq_redis()` — returns the ArqRedis pool from `app.state.arq_redis`
- `get_current_user()` — extracts JWT from `Authorization: Bearer` header, validates, loads user from DB. Returns `User` model or raises `401`.
- `get_current_user_optional()` — same but returns `None` if no token (for public endpoints).

The database engine and session factory are created at app startup (lifespan). Store on `app.state`.

**Step 2: Update `main.py` lifespan**

Add startup logic:
- Create async engine from `settings.DATABASE_URL`
- Create `async_sessionmaker`
- Create Redis client via `redis.asyncio.from_url(settings.REDIS_URL)`
- Create ArqRedis pool via `arq.create_pool(settings.arq_redis_settings)`
- Store all on `app.state`

Shutdown logic:
- Dispose engine
- Close Redis
- Close ArqRedis

**Step 3: Commit**

```bash
git add backend/app/api/
git commit -m "feat: add dependency injection for DB, Redis, arq, and auth"
```

---

### Task 5: Pydantic Schemas

**Files:**
- Create: `backend/app/schemas/__init__.py`
- Create: `backend/app/schemas/user.py`
- Create: `backend/app/schemas/recipe.py`
- Create: `backend/app/schemas/share.py`
- Create: `backend/app/schemas/common.py`
- Create: `backend/app/schemas/auth.py`
- Create: `backend/app/schemas/ai.py`

**Step 1: Create common schemas**

`common.py`:
- `PaginationParams` — `page: int = Field(1, ge=1)`, `page_size: int = Field(20, ge=1, le=100)`
- `PaginatedResponse[T]` — generic with `items: list[T]`, `total: int`, `page: int`, `page_size: int`, `total_pages: int`
- `ErrorResponse` — `detail: str`, `error_code: str | None = None`

**Step 2: Create domain schemas**

`user.py`:
- `UserResponse` — id, email, display_name, created_at
- `UserSearchResult` — id, email, display_name (for share user search)

`auth.py`:
- `RegisterRequest` — email (EmailStr, max_length=255), password (min_length=8, max_length=128), display_name (min_length=1, max_length=100)
- `LoginRequest` — email (EmailStr), password (str)
- `TokenResponse` — access_token, token_type="bearer"
- `RefreshResponse` — access_token, token_type="bearer"

`recipe.py`:
- `IngredientItem` — name (str, min_length=1), quantity (str), unit (str)
- `InstructionStep` — step (int, ge=1), text (str, min_length=1)
- `RecipeCreate` — name (min_length=1, max_length=200), description (max_length=2000, optional), ingredients (list[IngredientItem], min_length=1), instructions (list[InstructionStep], min_length=1), cuisine_type (optional, max_length=50), prep_time_minutes (optional, ge=0), cook_time_minutes (optional, ge=0), servings (optional, ge=1), difficulty (Literal["easy","medium","hard"], optional), image_url (optional)
- `RecipeUpdate` — all fields optional (partial update)
- `RecipeResponse` — all fields + id, user_id, is_ai_generated, public_link_token, source_url, embedding_status, created_at, updated_at, tags (list[str])
- `RecipeListItem` — id, name, cuisine_type, difficulty, prep_time_minutes, image_url, is_ai_generated, updated_at, tags (list[str])

`share.py`:
- `ShareRequest` — shared_with_email (EmailStr), permission (Literal["view","edit"])
- `ShareResponse` — id, recipe_id, shared_by_user_id, shared_with_user_id, permission, created_at
- `PublicLinkResponse` — public_url (str), token (UUID)

`ai.py`:
- `AIGenerateRequest` — prompt (str, max_length=1000), ingredients (list[str], optional)
- `AIParseRequest` — raw_text (str, max_length=10000)
- `RecipeQARequest` — question (str, max_length=500)
- `ImportUrlRequest` — url (HttpUrl)
- `JobResponse` — job_id (str)
- `JobStatusResponse` — job_id (str), status (str), result (dict | None), error (str | None)

**Step 3: Commit**

```bash
git add backend/app/schemas/
git commit -m "feat: add Pydantic v2 request/response schemas"
```

---

### Task 6: Authentication Service & Routes

**Files:**
- Create: `backend/app/services/__init__.py`
- Create: `backend/app/services/auth_service.py`
- Create: `backend/app/api/routes/__init__.py`
- Create: `backend/app/api/routes/auth.py`

**Step 1: Create `backend/app/services/auth_service.py`**

Functions:
- `hash_password(password: str) -> str` — bcrypt via passlib
- `verify_password(plain: str, hashed: str) -> bool`
- `create_access_token(user_id: UUID, jti: UUID) -> str` — 15-min TTL JWT
- `create_refresh_token(user_id: UUID, jti: UUID) -> str` — 7-day TTL JWT
- `decode_token(token: str) -> dict` — validates and returns payload
- `register(db, redis, email, password, display_name) -> tuple[User, str, str]` — creates user, access token, refresh token. Stores `session:{jti}` in Redis (TTL 24h). Raises 409 if email exists.
- `login(db, redis, email, password) -> tuple[User, str, str]` — validates credentials, creates tokens. Raises 401 if invalid.
- `refresh(db, redis, refresh_token: str) -> str` — validates refresh token, checks session exists in Redis, issues new access token.
- `logout(redis, jti: str)` — deletes `session:{jti}` from Redis.

**Step 2: Create `backend/app/api/routes/auth.py`**

Endpoints per authentication.md:
- `POST /auth/register` — rate limited 3/min per IP. Returns `TokenResponse` + sets refresh cookie.
- `POST /auth/login` — rate limited 5/min per IP. Returns `TokenResponse` + sets refresh cookie.
- `POST /auth/refresh` — reads refresh token from cookie, rate limited 10/min per user.
- `POST /auth/logout` — deletes session, clears cookie.

Cookie settings: `httpOnly=True`, `secure=True` (relaxed in dev), `samesite="lax"`, `path="/api/v1/auth"`.

**Step 3: Wire auth routes into main.py**

Create `backend/app/api/routes/__init__.py` with an `api_router` that includes all route modules.
Include `api_router` in `main.py` with prefix `/api/v1`.

**Step 4: Update `get_current_user` in `deps.py`**

Decode JWT from Bearer header, check `session:{jti}` exists in Redis, load user from DB. Raise 401 if any check fails.

**Step 5: Commit**

```bash
git add backend/app/services/auth_service.py backend/app/api/routes/
git commit -m "feat: implement JWT auth with register, login, refresh, logout"
```

---

### Task 7: Recipe CRUD Service

**Files:**
- Create: `backend/app/services/recipe_service.py`
- Create: `backend/app/api/routes/recipes.py`

**Step 1: Create `backend/app/services/recipe_service.py`**

Row-level security helpers (from security.md):
- `_require_owner(db, recipe_id, user_id) -> Recipe` — for mutations
- `_require_access(db, recipe_id, user_id, require_edit=False) -> tuple[Recipe, str]` — for reads/conditional edits

Service functions:
- `create(db, user_id, body: RecipeCreate) -> Recipe` — INSERT, return recipe
- `get(db, recipe_id, user_id) -> Recipe` — uses `_require_access`
- `list_user_recipes(db, user_id, page, page_size, tag_filter=None) -> tuple[list[Recipe], int]` — paginated, filtered by tag if provided. Always scope by user_id + deleted_at IS NULL.
- `update(db, recipe_id, user_id, body: RecipeUpdate) -> Recipe` — uses `_require_owner` for own recipes, `_require_access(require_edit=True)` for shared. Returns updated recipe.
- `delete(db, recipe_id, user_id)` — soft delete via `_require_owner`. Sets `deleted_at = now()`.
- `get_public(db, token: UUID) -> Recipe` — fetch by `public_link_token`, no auth. Returns 404 if not found or soft-deleted.

**Step 2: Create `backend/app/api/routes/recipes.py`**

Endpoints:
- `POST /recipes` (201) — create recipe. Enqueue `compute_embedding` job. Invalidate `user:{uuid}:recipes` cache.
- `GET /recipes` — list user's recipes with pagination + optional tag filter. Serve from `user:{uuid}:recipes` cache if warm.
- `GET /recipes/{recipe_id}` — get single recipe. Serve from `recipe:{uuid}` cache if warm.
- `PUT /recipes/{recipe_id}` — update recipe. Invalidate caches. Enqueue re-embed if text changed. Publish `recipe_updated` via Redis Pub/Sub.
- `DELETE /recipes/{recipe_id}` — soft delete. Invalidate caches. Delete Milvus vector. Publish `recipe_deleted`.
- `GET /recipes/public/{token}` — public view (no auth required).

**Step 3: Commit**

```bash
git add backend/app/services/recipe_service.py backend/app/api/routes/recipes.py
git commit -m "feat: implement recipe CRUD with RLS enforcement and cache integration"
```

---

### Task 8: Redis Cache Service

**Files:**
- Create: `backend/app/cache/__init__.py`
- Create: `backend/app/cache/redis_cache.py`

**Step 1: Create `backend/app/cache/redis_cache.py`**

Cache-aside implementation per caching-redis.md:
- `get_recipe(redis, recipe_id: UUID) -> dict | None` — `recipe:{uuid}` key
- `set_recipe(redis, recipe_id: UUID, data: dict, ttl=900)` — 15 min TTL
- `invalidate_recipe(redis, recipe_id: UUID)`
- `get_user_recipes(redis, user_id: UUID) -> dict | None` — `user:{uuid}:recipes`
- `set_user_recipes(redis, user_id: UUID, data: dict, ttl=600)` — 10 min TTL
- `invalidate_user_recipes(redis, user_id: UUID)`
- `get_search(redis, query_hash: str) -> dict | None` — `search:{hash}`
- `set_search(redis, query_hash: str, data: dict, ttl=300)` — 5 min TTL
- `check_ai_rate_limit(redis, user_id: UUID) -> bool` — check `ratelimit:ai:{uuid}` < 20
- `increment_ai_rate_limit(redis, user_id: UUID)` — INCR with 24h TTL

All functions wrap Redis calls in try/except for graceful degradation — if Redis is down, return None (cache miss) and log warning.

**Step 2: Commit**

```bash
git add backend/app/cache/
git commit -m "feat: add Redis cache-aside service with graceful degradation"
```

---

### Task 9: Recipe Tag Service & Routes

**Files:**
- Create: `backend/app/services/tag_service.py`
- Create: `backend/app/api/routes/tags.py`

**Step 1: Create `backend/app/services/tag_service.py`**

- `toggle_tag(db, user_id, recipe_id, tag) -> bool` — uses `_require_access(require_edit=False)`. If tag exists, delete it (return False). If not, create it (return True).
- `get_user_tags(db, user_id, recipe_id) -> list[str]` — returns tags for a specific recipe for this user.
- `list_tagged_recipes(db, user_id, tag, page, page_size) -> tuple[list, int]` — all recipes with given tag for this user.

**Step 2: Create `backend/app/api/routes/tags.py`**

- `POST /recipes/{recipe_id}/tags` — body: `{tag: "favorite"|"to_try"|"made_before"}`. Toggles tag.
- `GET /recipes/{recipe_id}/tags` — returns user's tags for this recipe.
- `DELETE /recipes/{recipe_id}/tags/{tag}` — removes specific tag.

**Step 3: Commit**

```bash
git add backend/app/services/tag_service.py backend/app/api/routes/tags.py
git commit -m "feat: implement recipe tagging (favorite, to_try, made_before)"
```

---

### Task 10: Prometheus Metrics & Structured Logging

**Files:**
- Create: `backend/app/metrics.py`
- Create: `backend/app/logging_config.py`

**Step 1: Create `backend/app/metrics.py`**

Custom Prometheus metrics per observability.md:
```python
from prometheus_client import Counter, Histogram, Gauge

redis_cache_hits = Counter("redis_cache_hits_total", "Redis cache hits", ["key_type"])
redis_cache_misses = Counter("redis_cache_misses_total", "Redis cache misses", ["key_type"])
milvus_query_duration = Histogram("milvus_query_duration_seconds", "Milvus query latency")
websocket_connections = Gauge("websocket_connections_active", "Active WebSocket connections")
task_queue_depth = Gauge("task_queue_depth", "arq queue depth", ["queue"])
task_processing_duration = Histogram("task_processing_duration_seconds", "Task processing time", ["task_type"])
ai_api_call_duration = Histogram("ai_api_call_duration_seconds", "AI API call latency", ["provider", "model"])
ai_api_errors = Counter("ai_api_errors_total", "AI API errors", ["provider", "error_type"])
```

**Step 2: Wire Prometheus instrumentator in `main.py`**

```python
from prometheus_fastapi_instrumentator import Instrumentator
Instrumentator().instrument(app).expose(app, include_in_schema=False)
```

**Step 3: Create `backend/app/logging_config.py`**

Configure structlog with JSON output, correlation IDs, timestamp, function name.

**Step 4: Commit**

```bash
git add backend/app/metrics.py backend/app/logging_config.py
git commit -m "feat: add Prometheus custom metrics and structured logging"
```

---

### Task 11: Frontend Project Scaffolding

**Files:**
- Create: `frontend/Dockerfile`
- Create: `frontend/package.json`
- Create: `frontend/tsconfig.json`
- Create: `frontend/tsconfig.app.json`
- Create: `frontend/tsconfig.node.json`
- Create: `frontend/vite.config.ts`
- Create: `frontend/tailwind.config.js`
- Create: `frontend/postcss.config.js`
- Create: `frontend/index.html`
- Create: `frontend/src/main.tsx`
- Create: `frontend/src/App.tsx`
- Create: `frontend/src/index.css`
- Create: `frontend/src/vite-env.d.ts`
- Create: `frontend/src/api/config.ts`
- Create: `frontend/src/api/client.ts`

**Step 1: Initialize Vite + React + TypeScript project**

Run inside frontend directory:
```bash
npm create vite@latest . -- --template react-ts
npm install
npm install tailwindcss @tailwindcss/vite
npm install react-router-dom @tanstack/react-query zustand axios
npm install framer-motion lucide-react usehooks-ts
npm install react-hook-form zod @hookform/resolvers
npm install react-hot-toast
npm install clsx tailwind-merge class-variance-authority
```

**Step 2: Create `frontend/Dockerfile`**

Multi-stage build:
- Stage 1: `node:20-alpine` — install deps, build
- Stage 2: `node:20-alpine` — serve with `npx serve` (or keep Vite dev server for dev)

For development, use Vite dev server with proxy:
```dockerfile
FROM node:20-alpine
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
EXPOSE 5173
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0"]
```

**Step 3: Configure Tailwind CSS**

`tailwind.config.js`:
```js
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: { extend: {} },
  plugins: [],
}
```

**Step 4: Create `frontend/src/api/config.ts`**

```typescript
export const config = {
  apiBaseUrl: import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000",
  wsBaseUrl: import.meta.env.VITE_WS_BASE_URL ?? "ws://localhost:8000",
} as const;
```

**Step 5: Create `frontend/src/api/client.ts`**

Axios instance with:
- `baseURL` from config
- Request interceptor to add `Authorization: Bearer {token}` from Zustand auth store
- Response interceptor: on 401, clear auth state and redirect to login

**Step 6: Create basic `App.tsx` with React Router**

Routes:
- `/` → redirect to `/dashboard` if authenticated, `/login` otherwise
- `/login` → LoginPage
- `/register` → RegisterPage
- `/dashboard` → Dashboard (protected)
- `/recipes/new` → CreateRecipe (protected)
- `/recipes/:id` → RecipeDetail (protected)
- `/recipes/:id/edit` → EditRecipe (protected)
- `/recipes/public/:token` → PublicRecipeView (no auth)
- `/discover` → Discover (protected)

**Step 7: Commit**

```bash
git add frontend/
git commit -m "feat: scaffold Vite React frontend with routing, Tailwind, and API client"
```

---

### Task 12: Frontend Auth Pages & Zustand Store

**Files:**
- Create: `frontend/src/store/authStore.ts`
- Create: `frontend/src/types/index.ts`
- Create: `frontend/src/pages/LoginPage.tsx`
- Create: `frontend/src/pages/RegisterPage.tsx`
- Create: `frontend/src/components/layout/AuthLayout.tsx`
- Create: `frontend/src/components/layout/AppLayout.tsx`
- Create: `frontend/src/components/layout/ProtectedRoute.tsx`

**Step 1: Create TypeScript types**

`frontend/src/types/index.ts`:
- `User` — id, email, display_name, created_at
- `Recipe` — all fields from RecipeResponse schema
- `RecipeListItem` — subset for grid views
- `Ingredient` — name, quantity, unit
- `InstructionStep` — step, text
- `ShareInfo` — id, recipe_id, shared_by_user_id, shared_with_user_id, permission, created_at
- `PaginatedResponse<T>` — items, total, page, page_size, total_pages
- `WSEvent` — event, timestamp, payload

**Step 2: Create `frontend/src/store/authStore.ts`**

Zustand store:
- State: `user: User | null`, `accessToken: string | null`, `isAuthenticated: boolean`
- Actions: `setAuth(user, token)`, `clearAuth()`, `setToken(token)`
- Token stored in memory only (not localStorage)

**Step 3: Create auth pages**

`LoginPage.tsx` — email/password form with react-hook-form + zod validation. Calls `POST /api/v1/auth/login`. On success, stores token in Zustand, redirects to dashboard.

`RegisterPage.tsx` — email/password/display_name form. Calls `POST /api/v1/auth/register`. On success, same as login.

**Step 4: Create layout components**

`AuthLayout.tsx` — centered card layout for login/register pages.
`AppLayout.tsx` — sidebar/header layout for authenticated pages.
`ProtectedRoute.tsx` — checks `isAuthenticated` from Zustand, redirects to `/login` if false.

**Step 5: Commit**

```bash
git add frontend/src/
git commit -m "feat: add auth pages, Zustand store, and protected routes"
```

---

## Phase 2: Search, Cache & Core UI (Tasks 13–21)

**Gate:** Hybrid search returns relevant results; Redis cache hit rate > 0% on repeated reads; Milvus collection queryable; full recipe CRUD works in UI.

---

### Task 13: Embedding Service Integration

**Files:**
- Create: `backend/app/vector/__init__.py`
- Create: `backend/app/vector/embeddings.py`
- Create: `backend/app/vector/milvus_client.py`

**Step 1: Create `backend/app/vector/embeddings.py`**

```python
import httpx
from app.config import settings

async def embed(text: str) -> list[float]:
    """Call RecipeBERT embedding service. Returns 768-dim vector."""
    async with httpx.AsyncClient(timeout=10.0) as http:
        resp = await http.post(
            f"{settings.EMBEDDING_BASE_URL}/embed",
            json={"inputs": text},
        )
        resp.raise_for_status()
        return resp.json()
```

Add tenacity retry for transient errors.

**Step 2: Create `backend/app/vector/milvus_client.py`**

- `init_collection()` — create `recipe_text_embeddings` collection if not exists. Schema from PRD §9.4: `id` (INT64 PK), `recipe_uuid` (VARCHAR), `embedding` (FLOAT_VECTOR 768), `cuisine_type` (VARCHAR). HNSW index (M=16, efConstruction=256).
- `upsert_embedding(recipe_uuid, embedding, cuisine_type)`
- `delete_embedding(recipe_uuid)`
- `search_similar(query_vector, top_k=10, cuisine_filter=None) -> list[dict]`

UUID to int64 conversion: `struct.unpack('>q', uuid.bytes[:8])[0]`

All functions wrapped in try/except for graceful degradation if Milvus is down.

**Step 3: Commit**

```bash
git add backend/app/vector/
git commit -m "feat: add embedding service client and Milvus vector store integration"
```

---

### Task 14: Background Worker (arq)

**Files:**
- Create: `backend/app/worker.py`

**Step 1: Create `backend/app/worker.py`**

Per python-backend.md:
- `compute_embedding(ctx, *, recipe_id: str)` — load recipe from DB, format text, call `embed()`, upsert to Milvus, update `embedding_status` on Recipe.
- Placeholder task functions for AI tasks (implemented in Phase 4):
  - `ai_recipe_generation_task`
  - `ai_parse_task`
  - `recipe_qa_task`
  - `ai_image_to_recipe_task`
  - `ai_parse_url_task`
- `WorkerSettings` class with `functions`, `redis_settings`, `max_jobs=10`, `job_timeout=120`, `keep_result=3600`, `retry_jobs=True`, `max_tries=3`
- `on_startup` hook: initialize DB session, Redis, Milvus connection
- `on_shutdown` hook: cleanup connections

**Step 2: Commit**

```bash
git add backend/app/worker.py
git commit -m "feat: add arq worker with embedding task and AI task stubs"
```

---

### Task 15: PostgreSQL Full-Text Search

**Files:**
- Create: `backend/app/services/search_service.py`

**Step 1: Create `backend/app/services/search_service.py`**

- `_pg_fulltext_search(db, query, user_id, page, page_size) -> list[dict]` — use `ts_query` against `search_vector` tsvector column. Rank with `ts_rank_cd`. Filter by `user_id` ownership OR active shares. Filter by `deleted_at IS NULL`.
- `hybrid_search(db, redis, query, user_id, filters, page, page_size) -> PaginatedResponse` — orchestrator function:
  1. Check search cache `search:{hash}` → return if cached
  2. Run PG full-text search
  3. If `FEATURE_MILVUS_SEARCH`: run Milvus ANN search in parallel
  4. If `FEATURE_HYDE_SEARCH`: use `hyde_embed(query)` instead of direct `embed(query)`
  5. Merge via RRF (`_rrf_merge`)
  6. Cache result
  7. Return paginated response

- `_rrf_merge(pg_results, milvus_results, page, page_size)` — Reciprocal Rank Fusion. For each result, score = Σ 1/(k + rank) where k=60 (standard). Deduplicate by recipe_id. Sort by fused score desc.

- `get_similar_recipes(db, recipe_id, user_id, top_k=5) -> list` — fetch recipe's embedding from Milvus, query nearest neighbors excluding self.

**Step 2: Commit**

```bash
git add backend/app/services/search_service.py
git commit -m "feat: implement hybrid search with PG full-text, Milvus ANN, and RRF fusion"
```

---

### Task 16: Search API Route

**Files:**
- Create: `backend/app/api/routes/search.py`

**Step 1: Create search route**

- `GET /search` — query params: `q` (search query), `cuisine` (optional), `min_prep_time`/`max_prep_time` (optional), `ingredients` (optional comma-separated), `tags` (optional), `page`, `page_size`. Calls `hybrid_search`. Returns `PaginatedResponse[RecipeListItem]`.
- `GET /recipes/{recipe_id}/similar` — returns top-5 similar recipes via Milvus.

**Step 2: Wire into api_router**

**Step 3: Commit**

```bash
git add backend/app/api/routes/search.py
git commit -m "feat: add search endpoint with filter support"
```

---

### Task 17: Sharing Service & Routes

**Files:**
- Create: `backend/app/services/share_service.py`
- Create: `backend/app/api/routes/share.py`

**Step 1: Create `backend/app/services/share_service.py`**

- `share_recipe(db, redis, recipe_id, owner_id, shared_with_email, permission) -> RecipeShare` — uses `_require_owner`. Lookup target user by email. Create `RecipeShare` row. Publish `recipe_shared` event via Redis Pub/Sub to `channel:user:{target_user_id}`. Raises 409 if already shared (and not revoked).
- `revoke_share(db, redis, share_id, owner_id)` — uses `_require_owner` on the recipe. Sets `revoked_at = now()`. Publishes `share_revoked` event.
- `generate_public_link(db, recipe_id, owner_id) -> UUID` — uses `_require_owner`. Sets `public_link_token = uuid4()` if not already set. Returns token.
- `revoke_public_link(db, recipe_id, owner_id)` — sets `public_link_token = None`.
- `list_shares(db, recipe_id, owner_id) -> list[RecipeShare]` — list active shares for a recipe.
- `list_shared_with_me(db, user_id, page, page_size) -> tuple[list, int]` — recipes shared with this user (non-revoked).
- `search_users(db, query: str, current_user_id) -> list[UserSearchResult]` — search users by email or display_name for sharing UI.

**Step 2: Create `backend/app/api/routes/share.py`**

- `POST /recipes/{recipe_id}/share` — body: ShareRequest. Returns ShareResponse.
- `DELETE /shares/{share_id}` — revoke share.
- `POST /recipes/{recipe_id}/public-link` — generate public link. Returns PublicLinkResponse.
- `DELETE /recipes/{recipe_id}/public-link` — revoke public link.
- `GET /recipes/{recipe_id}/shares` — list shares for a recipe (owner only).
- `GET /shared-with-me` — paginated list of recipes shared with current user.
- `GET /users/search?q=...` — search users for sharing UI.

**Step 3: Commit**

```bash
git add backend/app/services/share_service.py backend/app/api/routes/share.py
git commit -m "feat: implement recipe sharing with public links and user search"
```

---

### Task 18: Recipe Fork Endpoint

**Files:**
- Modify: `backend/app/services/recipe_service.py`
- Modify: `backend/app/api/routes/recipes.py`

**Step 1: Add fork to recipe service**

`fork(db, recipe_id, user_id) -> Recipe` — uses `_require_access(require_edit=False)`. Creates new Recipe owned by `user_id`. Copies: name, description, ingredients, instructions, cuisine_type, times, servings, difficulty, image_url. Does NOT copy: shares, tags, public_link_token, source_url. Sets `embedding_status = pending`. Prepends `"(forked from @{owner.display_name}) "` to description. Sets `is_ai_generated = original.is_ai_generated`.

**Step 2: Add fork route**

`POST /recipes/{recipe_id}/fork` — returns 201 with new RecipeResponse.

**Step 3: Commit**

```bash
git add backend/app/services/recipe_service.py backend/app/api/routes/recipes.py
git commit -m "feat: add recipe fork endpoint with attribution"
```

---

### Task 19: Install UI Components (shadcn/21st.dev)

**Files:**
- Create: `frontend/src/components/ui/` (multiple files from shadcn installs)
- Create: `frontend/src/lib/utils.ts`

**Step 1: Install shadcn/ui base and utility function**

```bash
npx shadcn@latest init
```

Create `frontend/src/lib/utils.ts`:
```typescript
import { clsx, type ClassValue } from "clsx"
import { twMerge } from "tailwind-merge"
export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}
```

**Step 2: Install the 5 PRD-specified components**

```bash
npx shadcn@latest add "https://21st.dev/r/minhxthanh/animated-glowing-search-bar"
npx shadcn@latest add "https://21st.dev/r/aceternity/focus-cards"
npx shadcn@latest add "https://21st.dev/r/jatin-yadav05/interactive-accordion"
npx shadcn@latest add "https://21st.dev/r/chetanverma16/input-with-tags"
npx shadcn@latest add "https://21st.dev/r/victorwelander/expandable-tabs"
```

**Step 3: Commit**

```bash
git add frontend/src/components/ui/ frontend/src/lib/
git commit -m "feat: install shadcn/ui + 5 custom components from 21st.dev"
```

---

### Task 20: Dashboard & Recipe Grid

**Files:**
- Create: `frontend/src/pages/Dashboard.tsx`
- Create: `frontend/src/components/recipe/RecipeGrid.tsx`
- Create: `frontend/src/components/recipe/RecipeCard.tsx`
- Create: `frontend/src/hooks/useRecipes.ts`
- Create: `frontend/src/hooks/useRecipeSearch.ts`

**Step 1: Create `frontend/src/hooks/useRecipes.ts`**

React Query hook:
- `useRecipes(tag?: string)` — fetches `GET /api/v1/recipes` with pagination and optional tag filter. Returns `{ data, isLoading, error, fetchNextPage }`.

**Step 2: Create `frontend/src/hooks/useRecipeSearch.ts`**

- `useRecipeSearch()` — debounced search query state. Calls `GET /api/v1/search?q=...` via React Query. Returns `{ query, setQuery, results, isSearching }`.

**Step 3: Create `Dashboard.tsx`**

Layout:
- `ExpandableTabs` at top for tab navigation (All, Favorites, To Try, Made Before, | , Shared With Me)
- `AnimatedGlowingSearchBar` always visible
- `RecipeGrid` using `FocusCards` for recipe display
- FAB or button for "+ New Recipe"
- Loading, error, and empty states per error-handling.md

**Step 4: Create `RecipeGrid.tsx`**

Maps recipe data to `FocusCards` format:
- `title` → recipe name
- `src` → recipe image_url or placeholder
- badge → "✨ AI" if `is_ai_generated`
- Click navigates to `/recipes/:id`

**Step 5: Commit**

```bash
git add frontend/src/pages/Dashboard.tsx frontend/src/components/recipe/ frontend/src/hooks/
git commit -m "feat: build dashboard with tabbed navigation, search bar, and recipe grid"
```

---

### Task 21: Recipe Detail & Form Pages

**Files:**
- Create: `frontend/src/pages/RecipeDetailPage.tsx`
- Create: `frontend/src/pages/CreateRecipePage.tsx`
- Create: `frontend/src/pages/EditRecipePage.tsx`
- Create: `frontend/src/components/recipe/RecipeForm.tsx`
- Create: `frontend/src/components/recipe/RecipeDetail.tsx`
- Create: `frontend/src/components/recipe/IngredientsList.tsx`
- Create: `frontend/src/components/recipe/InstructionsList.tsx`
- Create: `frontend/src/components/common/ConfirmDialog.tsx`

**Step 1: Create `RecipeForm.tsx`**

Shared form component for create and edit:
- react-hook-form + zod schema mirroring RecipeCreate Pydantic model
- Dynamic ingredient rows (add/remove): quantity, unit, name
- Dynamic instruction steps (add/remove, reorderable)
- Metadata fields: cuisine_type dropdown, prep_time, cook_time, servings, difficulty
- Image upload (drag & drop or file picker)
- `InputWithTags` for status tag chips (favorite, to_try, made_before)
- Submit button calls create or update API

**Step 2: Create `RecipeDetail.tsx`**

- `InteractiveAccordion` with sections: Ingredients, Instructions, Tips
- Metadata display (cuisine, times, servings, difficulty)
- Image display
- Action bar: Edit, Delete, Share, Tag, Fork
- "Similar Recipes" section (calls `/recipes/{id}/similar`)
- Delete confirmation dialog
- AI badge if `is_ai_generated`
- Source URL link if imported

**Step 3: Create page wrappers**

`RecipeDetailPage.tsx` — loads recipe via React Query, renders RecipeDetail.
`CreateRecipePage.tsx` — renders RecipeForm in create mode.
`EditRecipePage.tsx` — loads recipe, renders RecipeForm in edit mode with pre-filled data.

**Step 4: Commit**

```bash
git add frontend/src/pages/ frontend/src/components/
git commit -m "feat: add recipe detail, create, and edit pages with form validation"
```

---

## Phase 3: WebSockets & Real-Time (Tasks 22–25)

**Gate:** User A shares a recipe; User B receives WebSocket event within 1 second; public link works in incognito.

---

### Task 22: WebSocket Hub (Backend)

**Files:**
- Create: `backend/app/api/websocket.py`

**Step 1: Create WebSocket hub**

Per websocket-realtime.md:
- `WebSocket /ws` endpoint with JWT auth on handshake (token in query param)
- On connect: validate JWT, register connection, increment `websocket_connections_active` gauge, subscribe to Redis Pub/Sub `channel:user:{user_id}`, send `connection_ack` event
- On message: rate limit (10/min via `ratelimit:ws:{user_uuid}`), drop + send error event if exceeded
- Background task: listen to Redis Pub/Sub, forward events to WebSocket
- On disconnect: unsubscribe, decrement gauge, cleanup

Event envelope format:
```json
{"event": "event_name", "timestamp": "ISO8601", "payload": {}}
```

Publish helper function:
```python
async def publish_event(redis, user_id: UUID, event: str, payload: dict):
    """Publish event to user's Pub/Sub channel."""
    message = json.dumps({
        "event": event,
        "timestamp": datetime.utcnow().isoformat(),
        "payload": payload,
    })
    await redis.publish(f"channel:user:{user_id}", message)
```

**Step 2: Wire WebSocket route in main.py**

**Step 3: Commit**

```bash
git add backend/app/api/websocket.py
git commit -m "feat: implement WebSocket hub with JWT auth, Redis Pub/Sub, and rate limiting"
```

---

### Task 23: Real-Time Event Publishing

**Files:**
- Modify: `backend/app/services/recipe_service.py`
- Modify: `backend/app/services/share_service.py`

**Step 1: Add WebSocket event publishing to services**

In `share_service.share_recipe()`:
- After creating `RecipeShare`, publish `recipe_shared` to `channel:user:{shared_with_user_id}`
- Payload: `{recipe_id, shared_by, recipe_name}`

In `share_service.revoke_share()`:
- Publish `share_revoked` to `channel:user:{shared_with_user_id}`
- Payload: `{recipe_id}`

In `recipe_service.update()`:
- Query all active shares for this recipe
- Publish `recipe_updated` to each shared user's channel
- Payload: `{recipe_id, changed_fields}`

In `recipe_service.delete()`:
- Query all active shares
- Publish `recipe_deleted` to each shared user's channel
- Payload: `{recipe_id}`

**Step 2: Commit**

```bash
git add backend/app/services/
git commit -m "feat: add real-time event publishing for share and recipe mutations"
```

---

### Task 24: Frontend WebSocket Client

**Files:**
- Create: `frontend/src/hooks/useWebSocket.ts`
- Create: `frontend/src/store/wsStore.ts`
- Create: `frontend/src/store/notificationStore.ts`

**Step 1: Create `frontend/src/store/wsStore.ts`**

Zustand store for WebSocket state:
- `ws: WebSocket | null`
- `isConnected: boolean`
- `connect(token: string)` — creates WebSocket, adds event listeners
- `disconnect()`
- `reconnect()` — exponential backoff with jitter

**Step 2: Create `frontend/src/hooks/useWebSocket.ts`**

Hook that:
- Connects WebSocket when user authenticates
- Disconnects on logout
- Auto-reconnects on disconnect with exponential backoff + jitter
- Dispatches events to appropriate handlers:
  - `recipe_shared` → add to "Shared With Me" list, show toast, increment badge
  - `recipe_updated` → invalidate React Query cache for that recipe
  - `recipe_deleted` → remove from lists, show toast
  - `share_revoked` → remove from "Shared With Me"
  - `ai_job_progress` → update AI job state
  - `ai_job_complete` → finalize AI job result

**Step 3: Create `frontend/src/store/notificationStore.ts`**

- `sharedWithMeBadge: number` — incremented on `recipe_shared`, reset on tab focus
- `notifications: Notification[]` — list of recent events

**Step 4: Wire WebSocket connection in `AppLayout.tsx`**

Call `useWebSocket()` in the authenticated layout so it connects on login and stays connected.

**Step 5: Commit**

```bash
git add frontend/src/hooks/useWebSocket.ts frontend/src/store/
git commit -m "feat: add WebSocket client with auto-reconnect and real-time event handling"
```

---

### Task 25: Sharing UI

**Files:**
- Create: `frontend/src/components/recipe/ShareDialog.tsx`
- Create: `frontend/src/pages/SharedWithMePage.tsx`
- Create: `frontend/src/components/recipe/PublicRecipeView.tsx`

**Step 1: Create `ShareDialog.tsx`**

Modal dialog:
- Search input for users (calls `GET /users/search?q=...`)
- Permission selector (view/edit)
- Share button
- List of current shares with revoke buttons
- Public link section: generate/copy/revoke

**Step 2: Create `SharedWithMePage.tsx`**

- Lists recipes shared with current user (calls `GET /shared-with-me`)
- Uses `RecipeGrid` for display
- Real-time updates via WebSocket

**Step 3: Create `PublicRecipeView.tsx`**

- Page at `/recipes/public/:token`
- No auth required
- Read-only recipe display
- Clean, shareable layout

**Step 4: Commit**

```bash
git add frontend/src/components/recipe/ShareDialog.tsx frontend/src/pages/ frontend/src/components/recipe/PublicRecipeView.tsx
git commit -m "feat: add sharing UI with user search, public links, and shared-with-me page"
```

---

## Phase 4: AI Features (Tasks 26–34)

**Gate:** AI generation returns valid structured recipe ≥ 90%; parser correctly extracts fields; Recipe Q&A answers grounded in context; HyDE search improves recall; image-to-recipe works; URL import handles both regular and social URLs; jobs process via arq and report progress via WebSocket.

---

### Task 26: AI Service & LLM Client Setup

**Files:**
- Create: `backend/app/services/ai_service.py`
- Create: `backend/app/observability/__init__.py`
- Create: `backend/app/observability/opik_setup.py`

**Step 1: Create `backend/app/observability/opik_setup.py`**

Initialize Opik per llm-observability.md:
```python
import opik
from app.config import settings

def init_opik():
    if not settings.OPIK_ENABLED:
        return
    opik.configure(
        use_local=True if settings.OPIK_BASE_URL else False,
    )
```

**Step 2: Create `backend/app/services/ai_service.py`**

Per llm-observability.md — wrap client once:
```python
from opik.integrations.openai import track_openai
import openai
from app.config import settings

_PROVIDER_CONFIG = {
    "openrouter": {"api_key": settings.OPENROUTER_API_KEY, "base_url": "https://openrouter.ai/api/v1"},
    "google": {"api_key": settings.GOOGLE_API_KEY, "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/"},
    "openai": {"api_key": settings.OPENAI_API_KEY},
}
_raw_client = openai.AsyncOpenAI(**_PROVIDER_CONFIG[settings.AI_PROVIDER])
client = track_openai(_raw_client)
```

Functions (all decorated with `@opik.track`):
- `generate_recipe(prompt: str, ingredients: list[str] | None) -> dict` — LLM generates full recipe JSON matching RecipeCreate schema
- `parse_recipe_text(raw_text: str) -> dict` — LLM extracts structured recipe from unstructured text
- `recipe_qa(recipe: Recipe, question: str) -> str` — RAG Q&A grounded in recipe context (from ai-features.md)
- `image_to_recipe(image_bytes: bytes, mime_type: str) -> dict` — vision LLM extracts recipe from photo (from ai-features.md)
- `_format_recipe_for_context(recipe) -> str` — helper for recipe Q&A context
- `_llm_extract_recipe(text: str, source_url: str) -> dict` — shared LLM extraction used by URL import

All functions:
- Use `settings.AI_MODEL` (never hardcode model)
- Request `response_format={"type": "json_object"}` where applicable
- Wrap in try/except with Prometheus metrics tracking
- Include timeout via tenacity or httpx timeout

**Step 3: Commit**

```bash
git add backend/app/services/ai_service.py backend/app/observability/
git commit -m "feat: add AI service with Opik tracing and multi-provider support"
```

---

### Task 27: AI Recipe Generation Worker Task

**Files:**
- Modify: `backend/app/worker.py`

**Step 1: Implement `ai_recipe_generation_task`**

```python
@opik.track
async def ai_recipe_generation_task(ctx, *, prompt: str, user_id: str, job_id: str):
    redis = ctx["redis"]
    db = ctx["db"]
    try:
        # Publish progress
        await publish_event(redis, user_id, "ai_job_progress", {
            "job_id": job_id, "partial_text": "Generating recipe...", "progress_pct": 10
        })
        result = await generate_recipe(prompt)
        await publish_event(redis, user_id, "ai_job_progress", {
            "job_id": job_id, "partial_text": "Recipe generated, finalizing...", "progress_pct": 90
        })
        # Create draft recipe
        recipe = await recipe_service.create(db, UUID(user_id), RecipeCreate(**result))
        recipe.is_ai_generated = True
        await db.commit()
        # Publish completion
        await publish_event(redis, user_id, "ai_job_complete", {
            "job_id": job_id, "result": result, "error": None
        })
    except Exception as e:
        await publish_event(redis, user_id, "ai_job_complete", {
            "job_id": job_id, "result": None, "error": str(e)
        })
```

**Step 2: Implement `ai_parse_task`** (similar pattern for text parsing)

**Step 3: Commit**

```bash
git add backend/app/worker.py
git commit -m "feat: implement AI generation and parse worker tasks with WebSocket progress"
```

---

### Task 28: AI API Routes

**Files:**
- Create: `backend/app/api/routes/ai.py`

**Step 1: Create AI endpoints**

Per PRD §9.7:
- `POST /ai/generate` — check `FEATURE_AI_GENERATION`, check AI rate limit, enqueue `ai_recipe_generation_task`, return `202 {job_id}`
- `POST /ai/parse` — check `FEATURE_AI_GENERATION`, check rate limit, enqueue `ai_parse_task`, return `202 {job_id}`
- `POST /recipes/{recipe_id}/qa` — check `FEATURE_RECIPE_QA`, check rate limit, call `_require_access`, enqueue `recipe_qa_task`, return `202 {job_id}`
- `POST /recipes/from-image` — check `FEATURE_IMAGE_TO_RECIPE`, validate file (JPEG/PNG, ≤10MB), store image in Redis (TTL 10min), enqueue `ai_image_to_recipe_task`, return `202 {job_id}`. If `AI_PROVIDER=openai`, return 503.
- `POST /recipes/from-url` — check `FEATURE_URL_IMPORT`, run `_validate_import_url()` synchronously (SSRF check), check `source_url` dedup, enqueue `ai_parse_url_task`, return `202 {job_id}`. For social URLs: check `FEATURE_SOCIAL_IMPORT` and `SUPADATA_API_KEY`.
- `GET /jobs/{job_id}/status` — poll job status from arq

**Step 2: Implement SSRF validation**

`_validate_import_url()` per security.md — reject non-HTTPS, private/loopback IPs.

**Step 3: Wire AI routes into api_router**

**Step 4: Commit**

```bash
git add backend/app/api/routes/ai.py
git commit -m "feat: add AI endpoints with rate limiting and SSRF protection"
```

---

### Task 29: Recipe Q&A Worker Task

**Files:**
- Modify: `backend/app/worker.py`

**Step 1: Implement `recipe_qa_task`**

```python
@opik.track
async def recipe_qa_task(ctx, *, recipe_id: str, question: str, user_id: str, job_id: str):
    db = ctx["db"]
    redis = ctx["redis"]
    recipe = await db.get(Recipe, UUID(recipe_id))
    if not recipe:
        await publish_event(redis, user_id, "ai_job_complete", {
            "job_id": job_id, "result": None, "error": "Recipe not found"
        })
        return
    answer = await recipe_qa(recipe, question)
    await publish_event(redis, user_id, "ai_job_complete", {
        "job_id": job_id, "result": {"answer": answer}, "error": None
    })
```

**Step 2: Commit**

```bash
git add backend/app/worker.py
git commit -m "feat: implement recipe Q&A worker task with RAG grounding"
```

---

### Task 30: HyDE Search Integration

**Files:**
- Modify: `backend/app/services/search_service.py`

**Step 1: Implement `hyde_embed`**

Per ai-features.md and search-pipeline.md:
```python
@opik.track
async def hyde_embed(query: str) -> list[float]:
    # Check cache first: hyde_vector:{sha256(query)}
    # If miss: call LLM for hypothetical recipe, embed that text
    # Cache result with 5-min TTL
    # On failure: fall back to direct embed(query)
```

**Step 2: Update `hybrid_search` to use HyDE**

When `FEATURE_HYDE_SEARCH=True`:
- Use `hyde_embed(query)` instead of `embed(query)` for Milvus vector
- Cache HyDE vector separately from search results

**Step 3: Commit**

```bash
git add backend/app/services/search_service.py
git commit -m "feat: integrate HyDE search with LLM query expansion and caching"
```

---

### Task 31: Image-to-Recipe Worker Task

**Files:**
- Modify: `backend/app/worker.py`

**Step 1: Implement `ai_image_to_recipe_task`**

Per ai-features.md:
```python
@opik.track
async def ai_image_to_recipe_task(ctx, *, job_id: str, user_id: str):
    redis = ctx["redis"]
    # Retrieve image from Redis (stored by route handler)
    image_data = await redis.get(f"image:{job_id}")
    if not image_data:
        await publish_event(redis, user_id, "ai_job_complete", {
            "job_id": job_id, "result": None, "error": "Image expired"
        })
        return
    # Parse mime type from stored metadata
    result = await image_to_recipe(image_data, mime_type)
    if "error" in result:
        await publish_event(redis, user_id, "ai_job_complete", {
            "job_id": job_id, "result": None, "error": result["error"]
        })
        return
    await publish_event(redis, user_id, "ai_job_complete", {
        "job_id": job_id, "result": result, "error": None
    })
    # Clean up image from Redis
    await redis.delete(f"image:{job_id}")
```

**Step 2: Commit**

```bash
git add backend/app/worker.py
git commit -m "feat: implement image-to-recipe worker with vision LLM extraction"
```

---

### Task 32: URL Import Service & Worker Task

**Files:**
- Create: `backend/app/services/url_import_service.py`
- Modify: `backend/app/worker.py`

**Step 1: Create `backend/app/services/url_import_service.py`**

Full implementation per ai-features.md:
- `import_recipe_from_url(url) -> dict` — dispatcher
- `_is_social_url(url) -> bool`
- `_import_from_social(url) -> dict` — Supadata API path
- `_import_from_web(url) -> dict` — Schema.org JSON-LD fast path + LLM fallback
- `_parse_schema_recipe(data) -> dict` — map schema.org fields to RecipeCreate
- `_llm_extract_recipe(text, source_url) -> dict` — LLM extraction with `@opik.track`

**Step 2: Implement `ai_parse_url_task` in worker**

```python
@opik.track
async def ai_parse_url_task(ctx, *, url: str, user_id: str, job_id: str):
    redis = ctx["redis"]
    try:
        await publish_event(redis, user_id, "ai_job_progress", {
            "job_id": job_id, "partial_text": None, "progress_pct": 10
        })
        result = await import_recipe_from_url(url)
        await publish_event(redis, user_id, "ai_job_complete", {
            "job_id": job_id, "result": result, "error": None
        })
    except Exception as e:
        await publish_event(redis, user_id, "ai_job_complete", {
            "job_id": job_id, "result": None, "error": str(e)
        })
```

**Step 3: Commit**

```bash
git add backend/app/services/url_import_service.py backend/app/worker.py
git commit -m "feat: implement URL import with social media and schema.org support"
```

---

### Task 33: AI Recommendations (Milvus Centroid)

**Files:**
- Modify: `backend/app/services/search_service.py`
- Create: `backend/app/api/routes/discover.py`

**Step 1: Add recommendation logic**

`get_recommendations(db, redis, user_id, page, page_size)`:
1. Fetch user's recent recipe embeddings from Milvus (last 10)
2. Compute centroid vector (mean of embeddings)
3. Query Milvus for nearest neighbors outside user's collection
4. Cache result with 1-hour TTL
5. Return paginated list

**Step 2: Create discover route**

`GET /discover` — returns personalized recommendations. Requires `FEATURE_RECOMMENDATIONS` flag and user has ≥5 recipes. Falls back to popular recipes if insufficient data.

**Step 3: Commit**

```bash
git add backend/app/services/search_service.py backend/app/api/routes/discover.py
git commit -m "feat: add AI-powered recipe recommendations via Milvus centroid search"
```

---

### Task 34: Frontend AI Features UI

**Files:**
- Create: `frontend/src/pages/CreateRecipePage.tsx` (extend with AI tabs)
- Create: `frontend/src/components/ai/AIGeneratePanel.tsx`
- Create: `frontend/src/components/ai/AIParsePanel.tsx`
- Create: `frontend/src/components/ai/ImageImportPanel.tsx`
- Create: `frontend/src/components/ai/URLImportPanel.tsx`
- Create: `frontend/src/components/ai/RecipeQAPanel.tsx`
- Create: `frontend/src/hooks/useAIJob.ts`
- Create: `frontend/src/pages/DiscoverPage.tsx`

**Step 1: Create `frontend/src/hooks/useAIJob.ts`**

Hook for managing AI job lifecycle:
- Submit job via API
- Track `job_id`
- Listen for `ai_job_progress` / `ai_job_complete` WebSocket events
- Return `{ submitJob, progress, result, error, isProcessing }`

**Step 2: Create AI panels**

`AIGeneratePanel.tsx`:
- Prompt input + optional ingredient list
- Submit → shows streaming progress
- On complete → pre-fills recipe form

`AIParsePanel.tsx`:
- Large textarea for pasting unstructured text
- Submit → shows progress
- On complete → pre-fills recipe form

`ImageImportPanel.tsx`:
- Drag & drop / file picker (JPEG/PNG, max 10MB)
- Submit → upload + shows progress
- On complete → pre-fills recipe form

`URLImportPanel.tsx`:
- URL input field
- Submit → shows progress
- On complete → pre-fills recipe form

`RecipeQAPanel.tsx`:
- Chat-style interface on RecipeDetail page
- Question input
- Answer display (streamed via WebSocket)

**Step 3: Extend CreateRecipePage with AI options**

Tabs or buttons: "Manual", "✨ AI Generate", "Paste Text", "📷 From Photo", "🔗 From URL"

**Step 4: Create `DiscoverPage.tsx`**

- Displays personalized recommendations
- "Find Similar" on each card
- Loading/empty/error states

**Step 5: Commit**

```bash
git add frontend/src/components/ai/ frontend/src/hooks/useAIJob.ts frontend/src/pages/
git commit -m "feat: add AI feature UI panels with WebSocket progress streaming"
```

---

## Phase 5: Rate Limiting, Observability & Polish (Tasks 35–42)

**Gate:** Rate limiting works; Prometheus has ≥10 custom metrics; all features functional; `docker compose up` → fully functional; responsive UI.

---

### Task 35: Rate Limiting (slowapi)

**Files:**
- Create: `backend/app/api/rate_limit.py`
- Modify: `backend/app/api/routes/auth.py`
- Modify: `backend/app/api/routes/ai.py`
- Modify: `backend/app/main.py`

**Step 1: Create rate limit setup**

Per caching-redis.md:
- Initialize `slowapi.Limiter` with Redis backend
- Create rate limit key functions (by IP for auth, by user_id for API/AI)
- Define limits:
  - Login: 5/min per IP
  - Register: 3/min per IP
  - Refresh: 10/min per user
  - AI endpoints: 20/day per user
  - General API: 60/min per user

**Step 2: Apply rate limits to routes**

Decorate auth routes with IP-based limits.
Decorate AI routes with user-based daily limits.

**Step 3: Add 429 error handling on frontend**

Show "Too many requests" toast with retry timing.

**Step 4: Commit**

```bash
git add backend/app/api/rate_limit.py backend/app/api/routes/ backend/app/main.py
git commit -m "feat: add rate limiting with slowapi and Redis-backed counters"
```

---

### Task 36: Graceful Degradation

**Files:**
- Modify: `backend/app/services/search_service.py`
- Modify: `backend/app/cache/redis_cache.py`
- Modify: `backend/app/vector/milvus_client.py`

**Step 1: Audit all external service calls**

Per graceful-degradation.md:
- **Milvus down** → fall back to PG-only search, log warning
- **Redis down** → bypass cache, serve from PG, log warning
- **AI API down** → return 503 on AI endpoints, CRUD/search still works
- **Worker down** → jobs stay in Redis queue, process when recovered
- **Embedding service down** → recipe saves, `embedding_status=failed`, no Milvus upsert

**Step 2: Add try/except wrappers with fallbacks**

Ensure every external call (Redis, Milvus, AI API, embedding service) has:
- Timeout
- try/except with fallback behavior
- Warning-level structured log
- Prometheus error counter increment

**Step 3: Commit**

```bash
git add backend/app/services/ backend/app/cache/ backend/app/vector/
git commit -m "feat: add graceful degradation for all external service dependencies"
```

---

### Task 37: Error Handling & Retries

**Files:**
- Create: `backend/app/api/error_handlers.py`
- Modify: various service files

**Step 1: Create global error handlers**

Register exception handlers in `main.py`:
- Generic `Exception` → 500 with correlation ID
- `HTTPException` → pass through
- `RequestValidationError` → 422 with details
- `RateLimitExceeded` → 429 with `Retry-After`

**Step 2: Add tenacity retries per error-handling.md**

| Service | Max attempts | Backoff |
|---------|-------------|---------|
| Redis | 3 | 0.5s → 1s → 2s |
| Milvus | 3 | 1s → 2s → 4s |
| AI API | 3 | 2s → 4s → 8s |
| PostgreSQL | 2 | 0.5s → 1s |

Only retry transient errors. Log every retry at WARNING.

**Step 3: Commit**

```bash
git add backend/app/api/error_handlers.py backend/app/services/
git commit -m "feat: add global error handling and tenacity retries for external services"
```

---

### Task 38: Frontend Polish — Loading, Error, Empty States

**Files:**
- Create: `frontend/src/components/common/Skeleton.tsx`
- Create: `frontend/src/components/common/ErrorMessage.tsx`
- Create: `frontend/src/components/common/EmptyState.tsx`
- Modify: all page components

**Step 1: Create reusable state components**

`Skeleton.tsx` — loading skeleton for recipe cards and detail page.
`ErrorMessage.tsx` — error display with retry button.
`EmptyState.tsx` — friendly empty state with illustration/icon and action button.

**Step 2: Audit all pages for three-state handling**

Per error-handling.md, every data-fetching component must handle:
1. Loading → Skeleton/spinner
2. Error → ErrorMessage with retry
3. Empty → EmptyState with contextual message

Audit: Dashboard, RecipeDetail, SharedWithMe, Discover, Search results.

**Step 3: Add toast notifications**

Use `react-hot-toast` for:
- Mutation success (create, update, delete, share)
- Mutation failure (with error message)
- WebSocket events (share received, recipe updated)

**Step 4: Commit**

```bash
git add frontend/src/components/common/ frontend/src/pages/
git commit -m "feat: add loading skeletons, error states, empty states, and toast notifications"
```

---

### Task 39: Responsive Design Pass

**Files:**
- Modify: all page and component files

**Step 1: Responsive breakpoints**

Ensure all pages work at:
- Mobile: 375px+
- Tablet: 768px+
- Desktop: 1024px+

Key responsive adjustments:
- Recipe grid: 1 column on mobile, 2 on tablet, 3-4 on desktop
- Search bar: full width on mobile
- Recipe form: single column on mobile, two columns on desktop
- Share dialog: full screen on mobile, modal on desktop
- Navigation: hamburger menu on mobile

**Step 2: Test with Tailwind responsive utilities**

Use `sm:`, `md:`, `lg:` prefixes consistently.

**Step 3: Commit**

```bash
git add frontend/src/
git commit -m "feat: responsive design pass for mobile, tablet, and desktop"
```

---

### Task 40: Grafana Dashboard

**Files:**
- Modify: `monitoring/grafana/dashboards/recipe-system.json`

**Step 1: Create comprehensive Grafana dashboard**

Panels:
- HTTP Request Duration (p50, p95, p99) by endpoint
- HTTP Request Rate by status code
- Redis Cache Hit/Miss Rate
- Milvus Query Duration
- Active WebSocket Connections
- arq Queue Depth
- AI API Call Duration by provider
- AI API Error Rate
- Task Processing Duration by type

**Step 2: Commit**

```bash
git add monitoring/grafana/
git commit -m "feat: add pre-configured Grafana dashboard with all custom metrics"
```

---

### Task 41: Backend Tests

**Files:**
- Create: `backend/tests/__init__.py`
- Create: `backend/tests/conftest.py`
- Create: `backend/tests/test_auth.py`
- Create: `backend/tests/test_recipes.py`
- Create: `backend/tests/test_search.py`
- Create: `backend/tests/test_sharing.py`
- Create: `backend/tests/test_tags.py`
- Create: `backend/tests/test_ai.py`

**Step 1: Create test fixtures in `conftest.py`**

- Async test client (`httpx.AsyncClient`)
- Test database (in-memory SQLite or test PostgreSQL)
- Mock Redis
- Mock Milvus
- Test user factory
- Test recipe factory
- Auth helper (create authenticated client)

**Step 2: Write tests per testing.md**

Cover all P0 scenarios:
- S1: Create recipe → verify in DB
- S2: Edit recipe → verify update
- S3: Delete recipe → verify soft delete
- S4: Toggle tags → verify toggle behavior
- S5: Search → verify results include keyword and semantic matches
- S6: Register/login → verify JWT flow
- S7: Share → verify WebSocket event (mock)

Cover key P1 scenarios:
- AI generate → verify job enqueued
- AI parse → verify structured output
- Rate limiting → verify 429 after limit
- Public link → verify anonymous access
- Fork → verify attribution
- SSRF validation → verify private IPs rejected

**Step 3: Commit**

```bash
git add backend/tests/
git commit -m "test: add integration tests for auth, CRUD, search, sharing, and AI endpoints"
```

---

### Task 42: Final Integration & Boot Verification

**Files:**
- Modify: `docker-compose.yml` (final adjustments)
- Modify: `backend/app/main.py` (final wiring)
- Verify: all route registrations, startup hooks, shutdown hooks

**Step 1: Final wiring audit**

- Verify all routes are registered in `api_router`
- Verify lifespan handles all startup/shutdown
- Verify all env vars documented in `.env.example`
- Verify all healthchecks pass
- Verify Alembic migrations run on boot
- Verify worker starts and connects to all services

**Step 2: Boot test**

```bash
docker compose up --build
# Wait for all health checks
curl http://localhost:8000/health
curl http://localhost:9090/-/healthy
# Test frontend loads
curl http://localhost:5173
```

**Step 3: End-to-end smoke test**

1. Register a new user
2. Create a recipe
3. Search for it
4. Tag it as favorite
5. Share with another user (register second user)
6. Verify WebSocket notification
7. AI generate a recipe
8. View recommendations
9. Check Prometheus metrics at `/metrics`

**Step 4: Commit**

```bash
git add .
git commit -m "feat: final integration, boot verification, and smoke test pass"
```

---

## Summary of All Tasks

| Phase | Tasks | Description |
|-------|-------|-------------|
| **Phase 1** | 1–12 | Infrastructure, Docker Compose, backend scaffold, models, auth, CRUD, cache, metrics, frontend scaffold, auth UI |
| **Phase 2** | 13–21 | Embeddings, Milvus, worker, search pipeline, search UI, sharing backend, fork, UI components, dashboard, recipe pages |
| **Phase 3** | 22–25 | WebSocket hub, real-time events, frontend WS client, sharing UI |
| **Phase 4** | 26–34 | AI service, LLM client, generation, parse, Q&A, HyDE, image-to-recipe, URL import, recommendations, AI UI |
| **Phase 5** | 35–42 | Rate limiting, graceful degradation, error handling, UI polish, responsive design, Grafana, tests, final integration |

**Total: 42 tasks across 5 phases**

---

## Critical Path Dependencies

```
Task 1 (Docker Compose) → Task 2 (Backend scaffold) → Task 3 (Models)
Task 3 → Task 4 (DB session/deps) → Task 5 (Schemas) → Task 6 (Auth)
Task 6 → Task 7 (Recipe CRUD) → Task 8 (Cache)
Task 7 → Task 9 (Tags)
Task 2 → Task 10 (Metrics)
Task 1 → Task 11 (Frontend scaffold) → Task 12 (Auth UI)
Task 7 → Task 13 (Embeddings) → Task 14 (Worker) → Task 15 (Search)
Task 15 → Task 16 (Search API)
Task 7 → Task 17 (Sharing) → Task 18 (Fork)
Task 11 → Task 19 (UI components) → Task 20 (Dashboard) → Task 21 (Recipe pages)
Task 17 → Task 22 (WebSocket) → Task 23 (Events) → Task 24 (WS client) → Task 25 (Share UI)
Task 14 → Task 26 (AI service) → Task 27–32 (AI tasks)
Task 26 → Task 33 (Recommendations)
Task 24 + Task 26 → Task 34 (AI UI)
All → Task 35–42 (Polish)
```

## Key Files Reference

| Purpose | Path |
|---------|------|
| Docker orchestration | `docker-compose.yml` |
| Backend entry point | `backend/app/main.py` |
| Settings / env config | `backend/app/config.py` |
| DB models | `backend/app/models/*.py` |
| Pydantic schemas | `backend/app/schemas/*.py` |
| Route handlers | `backend/app/api/routes/*.py` |
| Dependency injection | `backend/app/api/deps.py` |
| Business logic | `backend/app/services/*.py` |
| Redis cache | `backend/app/cache/redis_cache.py` |
| Milvus + embeddings | `backend/app/vector/*.py` |
| Background worker | `backend/app/worker.py` |
| WebSocket hub | `backend/app/api/websocket.py` |
| Prometheus metrics | `backend/app/metrics.py` |
| Frontend entry | `frontend/src/main.tsx` |
| React Router | `frontend/src/App.tsx` |
| API client | `frontend/src/api/client.ts` |
| Zustand stores | `frontend/src/store/*.ts` |
| React Query hooks | `frontend/src/hooks/*.ts` |
| Pages | `frontend/src/pages/*.tsx` |
| UI components | `frontend/src/components/ui/*.tsx` |
| Monitoring | `monitoring/prometheus.yml` |
