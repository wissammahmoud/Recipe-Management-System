"""Redis cache-aside implementation with graceful degradation.

Every Redis operation is wrapped in try/except so that Redis unavailability
never crashes the application — callers receive None (cache miss) and the
app falls through to the database.

Key schema (from caching-redis.md):
  recipe:{uuid}              — recipe detail         (TTL 15 min)
  search:{sha256(query+f)}   — search results        (TTL 5 min)
  hyde_vector:{sha256(query)} — HyDE embedding vector (TTL 5 min)
  user:{uuid}:recipes        — user recipe list      (TTL 10 min)
  ratelimit:ai:{uuid}        — AI daily call counter (TTL 24 h, max 20)
"""

from __future__ import annotations

import hashlib
import json
from uuid import UUID

from redis.asyncio import Redis
import structlog

logger = structlog.get_logger()

# ---------------------------------------------------------------------------
# TTLs (seconds)
# ---------------------------------------------------------------------------
RECIPE_TTL = 900  # 15 min
SEARCH_TTL = 300  # 5 min
HYDE_VECTOR_TTL = 300  # 5 min
USER_RECIPES_TTL = 600  # 10 min
AI_RATE_LIMIT_TTL = 86400  # 24 hours
AI_DAILY_LIMIT = 100

# TODO: Wire Prometheus metrics (redis_cache_hits_total / redis_cache_misses_total)
#       from app.metrics once Task 10 (custom Prometheus metrics) is complete.


# ---------------------------------------------------------------------------
# Key helpers
# ---------------------------------------------------------------------------

def _search_cache_key(query: str, filters: dict) -> str:
    """Generate deterministic cache key for search results."""
    raw = f"{query}:{json.dumps(filters, sort_keys=True)}"
    return f"search:{hashlib.sha256(raw.encode()).hexdigest()}"


def _hyde_cache_key(query: str) -> str:
    """Generate deterministic cache key for a HyDE embedding vector."""
    return f"hyde_vector:{hashlib.sha256(query.encode()).hexdigest()}"


# ---------------------------------------------------------------------------
# Recipe detail cache
# ---------------------------------------------------------------------------

async def get_recipe(redis: Redis, recipe_id: UUID) -> dict | None:
    """Get cached recipe detail. Returns None on miss or Redis failure."""
    try:
        data = await redis.get(f"recipe:{recipe_id}")
        if data:
            logger.debug("cache_hit", key_type="recipe", recipe_id=str(recipe_id))
            return json.loads(data)
        logger.debug("cache_miss", key_type="recipe", recipe_id=str(recipe_id))
        return None
    except Exception:
        logger.warning("redis_error", operation="get_recipe", recipe_id=str(recipe_id))
        return None


async def set_recipe(redis: Redis, recipe_id: UUID, data: dict) -> None:
    """Cache recipe detail with TTL."""
    try:
        await redis.setex(
            f"recipe:{recipe_id}",
            RECIPE_TTL,
            json.dumps(data, default=str),
        )
    except Exception:
        logger.warning("redis_error", operation="set_recipe", recipe_id=str(recipe_id))


async def invalidate_recipe(redis: Redis, recipe_id: UUID) -> None:
    """Remove recipe from cache after mutation."""
    try:
        await redis.delete(f"recipe:{recipe_id}")
    except Exception:
        logger.warning("redis_error", operation="invalidate_recipe", recipe_id=str(recipe_id))


# ---------------------------------------------------------------------------
# User recipe list cache
# ---------------------------------------------------------------------------

async def get_user_recipes(redis: Redis, user_id: UUID) -> dict | None:
    """Get cached user recipe list. Returns None on miss or Redis failure."""
    try:
        data = await redis.get(f"user:{user_id}:recipes")
        if data:
            logger.debug("cache_hit", key_type="user_recipes", user_id=str(user_id))
            return json.loads(data)
        logger.debug("cache_miss", key_type="user_recipes", user_id=str(user_id))
        return None
    except Exception:
        logger.warning("redis_error", operation="get_user_recipes", user_id=str(user_id))
        return None


async def set_user_recipes(redis: Redis, user_id: UUID, data: dict) -> None:
    """Cache user recipe list with TTL."""
    try:
        await redis.setex(
            f"user:{user_id}:recipes",
            USER_RECIPES_TTL,
            json.dumps(data, default=str),
        )
    except Exception:
        logger.warning("redis_error", operation="set_user_recipes", user_id=str(user_id))


async def invalidate_user_recipes(redis: Redis, user_id: UUID) -> None:
    """Remove user recipe list from cache after mutation."""
    try:
        await redis.delete(f"user:{user_id}:recipes")
    except Exception:
        logger.warning("redis_error", operation="invalidate_user_recipes", user_id=str(user_id))


# ---------------------------------------------------------------------------
# Search results cache
# ---------------------------------------------------------------------------

async def get_search(redis: Redis, query: str, filters: dict) -> dict | None:
    """Get cached search results. Returns None on miss or Redis failure."""
    try:
        key = _search_cache_key(query, filters)
        data = await redis.get(key)
        if data:
            logger.debug("cache_hit", key_type="search", query=query)
            return json.loads(data)
        logger.debug("cache_miss", key_type="search", query=query)
        return None
    except Exception:
        logger.warning("redis_error", operation="get_search")
        return None


async def set_search(redis: Redis, query: str, filters: dict, data: dict) -> None:
    """Cache search results with TTL."""
    try:
        key = _search_cache_key(query, filters)
        await redis.setex(key, SEARCH_TTL, json.dumps(data, default=str))
    except Exception:
        logger.warning("redis_error", operation="set_search")


# ---------------------------------------------------------------------------
# HyDE embedding vector cache
# ---------------------------------------------------------------------------

async def get_hyde_vector(redis: Redis, query: str) -> list[float] | None:
    """Get cached HyDE embedding vector. Returns None on miss or Redis failure."""
    try:
        key = _hyde_cache_key(query)
        data = await redis.get(key)
        if data:
            logger.debug("cache_hit", key_type="hyde_vector", query=query)
            return json.loads(data)
        logger.debug("cache_miss", key_type="hyde_vector", query=query)
        return None
    except Exception:
        logger.warning("redis_error", operation="get_hyde_vector")
        return None


async def set_hyde_vector(redis: Redis, query: str, vector: list[float]) -> None:
    """Cache HyDE embedding vector with TTL."""
    try:
        key = _hyde_cache_key(query)
        await redis.setex(key, HYDE_VECTOR_TTL, json.dumps(vector))
    except Exception:
        logger.warning("redis_error", operation="set_hyde_vector")


# ---------------------------------------------------------------------------
# AI rate limiting
# ---------------------------------------------------------------------------

async def check_ai_rate_limit(redis: Redis, user_id: UUID) -> bool:
    """Check if user is within daily AI call limit.

    Returns True if the user is ALLOWED to make another AI call.
    Returns True on Redis failure (graceful degradation — allow the call).
    """
    try:
        key = f"ratelimit:ai:{user_id}"
        count = await redis.get(key)
        if count is not None and int(count) >= AI_DAILY_LIMIT:
            return False
        return True
    except Exception:
        logger.warning("redis_error", operation="check_ai_rate_limit", user_id=str(user_id))
        return True  # graceful degradation: allow if Redis is down


async def increment_ai_rate_limit(redis: Redis, user_id: UUID) -> None:
    """Atomically increment AI call counter and ensure TTL is set."""
    try:
        key = f"ratelimit:ai:{user_id}"
        pipe = redis.pipeline()
        pipe.incr(key)
        pipe.expire(key, AI_RATE_LIMIT_TTL)
        await pipe.execute()
    except Exception:
        logger.warning("redis_error", operation="increment_ai_rate_limit", user_id=str(user_id))
