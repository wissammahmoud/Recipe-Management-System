"""Shared pytest fixtures for unit and integration tests.

Unit tests use pure mocks (no real services).
Integration tests use httpx AsyncClient with the FastAPI app and mocked dependencies.

Run inside Docker:
    docker compose exec api pytest -xvs
"""
import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

# Must be set before importing app modules that read settings at import time
os.environ.setdefault("OPIK_ENABLED", "false")
os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://user:changeme@postgres:5432/recipes")
os.environ.setdefault("REDIS_URL", "redis://redis:6379/0")
os.environ.setdefault("JWT_SECRET", "test-secret-do-not-use-in-production")
os.environ.setdefault("STATIC_IMAGES_PATH", "/tmp/test-static")

import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport

from app.api.deps import get_arq_redis, get_current_user, get_db, get_redis
from app.models.user import User
from app.services import auth_service


# ---------------------------------------------------------------------------
# Data factories
# ---------------------------------------------------------------------------


def make_user(**overrides) -> MagicMock:
    """Build a mock User ORM object."""
    u = MagicMock(spec=User)
    u.id = overrides.get("id", uuid4())
    u.email = overrides.get("email", "test@example.com")
    u.display_name = overrides.get("display_name", "Test User")
    u.password_hash = overrides.get(
        "password_hash", auth_service.hash_password("password123")
    )
    u.created_at = overrides.get("created_at", datetime.now(timezone.utc))
    u.updated_at = overrides.get("updated_at", datetime.now(timezone.utc))
    return u


def make_recipe_dict(user_id=None, **overrides) -> dict:
    """Build a recipe dict matching RecipeResponse schema."""
    rid = overrides.get("id", uuid4())
    uid = user_id or uuid4()
    return {
        "id": rid,
        "user_id": uid,
        "name": overrides.get("name", "Test Recipe"),
        "description": overrides.get("description", "A delicious test recipe"),
        "cuisine_type": overrides.get("cuisine_type", "Italian"),
        "prep_time_minutes": overrides.get("prep_time_minutes", 15),
        "cook_time_minutes": overrides.get("cook_time_minutes", 30),
        "servings": overrides.get("servings", 4),
        "difficulty": overrides.get("difficulty", "easy"),
        "ingredients": overrides.get(
            "ingredients", [{"name": "pasta", "quantity": "200", "unit": "g"}]
        ),
        "instructions": overrides.get(
            "instructions", [{"step": 1, "text": "Boil water and cook pasta."}]
        ),
        "image_url": overrides.get("image_url", None),
        "is_ai_generated": overrides.get("is_ai_generated", False),
        "public_link_token": overrides.get("public_link_token", None),
        "source_url": overrides.get("source_url", None),
        "embedding_status": overrides.get("embedding_status", "pending"),
        "created_at": overrides.get("created_at", datetime.now(timezone.utc)),
        "updated_at": overrides.get("updated_at", datetime.now(timezone.utc)),
        "tags": overrides.get("tags", []),
    }


def make_recipe_mock(user_id=None, **overrides):
    """Build a mock Recipe ORM object with proper attribute access.

    Uses SimpleNamespace instead of MagicMock to avoid the MagicMock(name=...)
    gotcha where 'name' configures the mock's repr rather than its .name attribute.
    """
    data = make_recipe_dict(user_id=user_id, **overrides)
    return SimpleNamespace(**data)


# ---------------------------------------------------------------------------
# Shared fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def mock_user():
    return make_user()


@pytest.fixture
def mock_recipe(mock_user):
    return make_recipe_dict(user_id=mock_user.id)


@pytest.fixture
def mock_redis():
    redis = AsyncMock()
    redis.get = AsyncMock(return_value=None)
    redis.set = AsyncMock()
    redis.setex = AsyncMock()
    redis.delete = AsyncMock()
    redis.exists = AsyncMock(return_value=0)
    redis.incr = AsyncMock(return_value=1)
    redis.expire = AsyncMock()
    redis.publish = AsyncMock()
    return redis


@pytest.fixture
def mock_arq():
    arq = AsyncMock()
    job = MagicMock()
    job.job_id = "test-job-id-123"
    arq.enqueue_job = AsyncMock(return_value=job)
    return arq


@pytest.fixture
def mock_db():
    db = AsyncMock()
    db.execute = AsyncMock()
    db.add = MagicMock()
    db.commit = AsyncMock()
    db.refresh = AsyncMock()
    db.scalar = AsyncMock(return_value=None)
    return db


@pytest.fixture
def auth_headers(mock_user):
    """Bearer token headers for the mock_user."""
    jti = uuid4()
    token = auth_service.create_access_token(mock_user.id, jti)
    return {"Authorization": f"Bearer {token}"}


# ---------------------------------------------------------------------------
# FastAPI test client (dependency-overridden)
# ---------------------------------------------------------------------------


@asynccontextmanager
async def _null_lifespan(app):
    """Replace the real lifespan so tests don't need live DB/Redis."""
    app.state.async_session = None
    app.state.redis = None
    app.state.arq_redis = None
    yield


@pytest_asyncio.fixture
async def client(mock_user, mock_db, mock_redis, mock_arq):
    """Authenticated AsyncClient — all external deps are mocked."""
    from app.main import app

    original_lifespan = app.router.lifespan_context
    app.router.lifespan_context = _null_lifespan

    async def _get_db():
        yield mock_db

    app.dependency_overrides[get_db] = _get_db
    app.dependency_overrides[get_redis] = lambda: mock_redis
    app.dependency_overrides[get_arq_redis] = lambda: mock_arq
    app.dependency_overrides[get_current_user] = lambda: mock_user

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        yield ac

    app.dependency_overrides.clear()
    app.router.lifespan_context = original_lifespan


@pytest_asyncio.fixture
async def anon_client(mock_db, mock_redis, mock_arq):
    """Unauthenticated AsyncClient — auth dependency NOT overridden."""
    from app.main import app

    original_lifespan = app.router.lifespan_context
    app.router.lifespan_context = _null_lifespan

    async def _get_db():
        yield mock_db

    app.dependency_overrides[get_db] = _get_db
    app.dependency_overrides[get_redis] = lambda: mock_redis
    app.dependency_overrides[get_arq_redis] = lambda: mock_arq

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        yield ac

    app.dependency_overrides.clear()
    app.router.lifespan_context = original_lifespan
