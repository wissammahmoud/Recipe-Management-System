---
description: Python/FastAPI backend code style and patterns
globs: backend/**
---

# Python Backend Rules

## Settings Reference (`backend/app/config.py`)

```python
from pydantic_settings import BaseSettings
from pydantic import ConfigDict

class Settings(BaseSettings):
    model_config = ConfigDict(env_file=".env", extra="ignore")

    # App
    APP_VERSION: str = "1.0.0"

    # Database
    DATABASE_URL: str                          # postgresql+asyncpg://...
    POSTGRES_DB: str = "recipes"

    # Redis
    REDIS_URL: str = "redis://redis:6379/0"

    # Milvus
    MILVUS_HOST: str = "milvus"
    MILVUS_PORT: int = 19530

    # JWT
    JWT_SECRET: str
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # CORS
    FRONTEND_URL: str = "http://localhost:5173"

    # AI provider (one active at a time)
    AI_PROVIDER: str = "openrouter"            # openrouter | google | openai
    AI_MODEL: str = "qwen/qwen3-next-80b-a3b-instruct:free:free"
    OPENROUTER_API_KEY: str = ""
    GOOGLE_API_KEY: str = ""
    OPENAI_API_KEY: str = ""

    # Embedding service (internal Docker Compose service)
    EMBEDDING_BASE_URL: str = "http://embeddings:80"

    # Image storage
    STATIC_IMAGES_PATH: str = "/app/static/images"

    # Social import
    SUPADATA_API_KEY: str = ""

    # Opik LLM observability
    OPIK_BASE_URL: str = ""
    OPIK_PROJECT_NAME: str = "recipe-management"
    OPIK_ENABLED: bool = True

    # arq worker Redis settings — separate pool from the cache Redis client
    @property
    def arq_redis_settings(self) -> "RedisSettings":
        from arq.connections import RedisSettings
        from urllib.parse import urlparse
        u = urlparse(self.REDIS_URL)
        return RedisSettings(
            host=u.hostname,
            port=u.port or 6379,
            database=int((u.path or "/0").lstrip("/")),
        )

    # Feature flags (canonical defaults — True = MVP on, False = stretch/off)
    FEATURE_AI_GENERATION: bool = True
    FEATURE_PUBLIC_SHARING: bool = True
    FEATURE_RECOMMENDATIONS: bool = True
    FEATURE_MILVUS_SEARCH: bool = True
    FEATURE_HYDE_SEARCH: bool = True
    FEATURE_RECIPE_QA: bool = True
    FEATURE_IMAGE_TO_RECIPE: bool = True
    FEATURE_URL_IMPORT: bool = True
    FEATURE_SOCIAL_IMPORT: bool = True
    FEATURE_IMAGE_SEARCH: bool = False

settings = Settings()
```

- **ALL endpoints must be `async def`**. No sync handlers.
- **Pydantic v2 models** for every request body and response. Never return raw dicts.
- **Dependency injection** for DB sessions, Redis, current user. Use `Depends()`.
- Type hints on every function signature. Use `UUID` not `str` for IDs.
- Errors: raise `HTTPException` with appropriate status codes. Never return 200 with an error body.
- Naming: `snake_case` for files, functions, variables. Models are `PascalCase`.
- Use `async with` for database sessions. Never leave sessions open.
- Alembic for ALL schema changes. Never raw `CREATE TABLE` in application code.
- Do NOT use synchronous ORM calls. Everything is async.
- Do NOT use `SELECT *`. Explicitly select needed columns.
- Do NOT call Milvus or AI APIs from the request thread without a timeout.
- Do NOT skip Pydantic validation. No raw dict responses.
- Do NOT query a recipe by ID alone — always use `_require_owner` or `_require_access` from `security.md`.

## Correct Endpoint Pattern

```python
from arq import ArqRedis

@router.post("/recipes", response_model=RecipeResponse, status_code=201)
async def create_recipe(
    body: RecipeCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
    redis: Redis = Depends(get_redis),
    arq_redis: ArqRedis = Depends(get_arq_redis),  # separate from cache Redis
):
    recipe = await recipe_service.create(db, user.id, body)
    await cache.invalidate_user_recipes(redis, user.id)
    await arq_redis.enqueue_job("compute_embedding", recipe_id=str(recipe.id))
    return recipe
```

`get_arq_redis` returns the `ArqRedis` pool (created at startup via `arq.create_pool()`). Keep it separate from `get_redis` (the plain `redis.asyncio.Redis` used for caching) — they serve different purposes and have different connection options.

## Health Check Endpoint

Every response from `/health` must use this exact schema so Docker, load balancers, and monitoring all agree:

```python
@router.get("/health", include_in_schema=False)
async def health() -> dict:
    return {"status": "ok", "version": settings.APP_VERSION}
```

Returns `200 {"status": "ok"}` when the app process is alive. Does **not** check DB or Redis — those have their own Docker `healthcheck` commands.

## Alembic Async Setup

Alembic's default `env.py` is synchronous. Override it for async SQLAlchemy:

```python
# alembic/env.py (key section)
from sqlalchemy.ext.asyncio import async_engine_from_config
from app.config import settings
from app.models import Base  # import all models so autogenerate sees them

def run_migrations_online() -> None:
    connectable = async_engine_from_config(
        {"sqlalchemy.url": settings.DATABASE_URL},
        prefix="sqlalchemy.",
    )
    async def do_run():
        async with connectable.connect() as connection:
            await connection.run_sync(context.run_migrations)
    asyncio.run(do_run())
```

`alembic.ini` must point `sqlalchemy.url` at the async driver (`postgresql+asyncpg://`).

## arq WorkerSettings

Define in `backend/app/worker.py`:

```python
from arq import cron
from app.config import settings

# --- task functions (decorated with @opik.track) ---
async def compute_embedding(ctx, *, recipe_id: str): ...
async def ai_recipe_generation_task(ctx, *, prompt: str, user_id: str): ...
async def ai_parse_task(ctx, *, raw_text: str, user_id: str): ...
async def recipe_qa_task(ctx, *, recipe_id: str, question: str, user_id: str): ...
async def ai_image_to_recipe_task(ctx, *, job_id: str, user_id: str): ...
async def ai_parse_url_task(ctx, *, url: str, user_id: str): ...

class WorkerSettings:
    functions = [
        compute_embedding,
        ai_recipe_generation_task,
        ai_parse_task,
        recipe_qa_task,
        ai_image_to_recipe_task,
        ai_parse_url_task,
    ]
    redis_settings = settings.arq_redis_settings  # arq.connections.RedisSettings
    max_jobs = 10
    job_timeout = 120        # seconds before a job is killed
    keep_result = 3600       # seconds to keep job result in Redis
    retry_jobs = True
    max_tries = 3
```

Start the worker: `arq app.worker.WorkerSettings`
