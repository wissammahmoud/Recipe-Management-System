import os
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from prometheus_fastapi_instrumentator import Instrumentator
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
import redis.asyncio as aioredis
from arq import create_pool

from app.config import settings
from app.logging_config import setup_logging
from app.rate_limit import limiter

setup_logging()
logger = structlog.get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage application lifecycle — startup and shutdown."""
    logger.info("starting_up", version=settings.APP_VERSION)

    # SQLAlchemy async engine + session factory
    engine = create_async_engine(
        settings.DATABASE_URL,
        echo=False,
        pool_size=20,
        max_overflow=10,
    )
    app.state.engine = engine
    app.state.async_session = async_sessionmaker(engine, expire_on_commit=False)

    # Redis client for caching and Pub/Sub
    app.state.redis = aioredis.from_url(
        settings.REDIS_URL,
        decode_responses=True,
    )

    # arq Redis pool for job enqueueing (separate from cache Redis)
    try:
        app.state.arq_redis = await create_pool(settings.arq_redis_settings)
    except Exception as exc:
        logger.warning("arq_pool_creation_failed", error=str(exc))
        app.state.arq_redis = None

    yield

    # Shutdown: clean up connections
    logger.info("shutting_down")
    await engine.dispose()
    await app.state.redis.close()
    if app.state.arq_redis:
        await app.state.arq_redis.close()


app = FastAPI(
    title="Recipe Management API",
    version=settings.APP_VERSION,
    lifespan=lifespan,
)

# Rate limiting (slowapi)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# CORS — explicit origin, never wildcard with credentials
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.FRONTEND_URL],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)

# Prometheus metrics at /metrics
Instrumentator().instrument(app).expose(app, include_in_schema=False)

# Static files for uploaded images
os.makedirs(settings.STATIC_IMAGES_PATH, exist_ok=True)
app.mount("/static", StaticFiles(directory="/app/static"), name="static")


# API routes
from app.api.routes import api_router

app.include_router(api_router, prefix="/api/v1")

# WebSocket route (no /api/v1 prefix — mounted at /ws)
from app.api.websocket import router as ws_router  # noqa: E402

app.include_router(ws_router)


@app.get("/health", include_in_schema=False)
async def health():
    """Liveness probe — returns 200 when the process is alive."""
    return {"status": "ok", "version": settings.APP_VERSION}
