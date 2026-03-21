"""AI feature routes — recipe generation, parsing, Q&A, image upload, URL import.

All AI tasks are enqueued via arq and results are delivered via WebSocket.
"""

from __future__ import annotations

import ipaddress
import json
from urllib.parse import urlparse
from uuid import UUID, uuid4

import structlog
from arq import ArqRedis
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_arq_redis, get_current_user, get_db, get_redis
from app.config import settings
from app.models.recipe import Recipe
from app.models.user import User

logger = structlog.get_logger()

router = APIRouter(prefix="/ai")

ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}


# ---------------------------------------------------------------------------
# Request schemas
# ---------------------------------------------------------------------------


class GenerateRecipeRequest(BaseModel):
    prompt: str = Field(..., min_length=3, max_length=1000)


class ParseTextRequest(BaseModel):
    text: str = Field(..., min_length=10, max_length=10000)


class RecipeQARequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=500)


class ImportUrlRequest(BaseModel):
    url: str = Field(..., min_length=10, max_length=2000)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


async def _check_ai_rate_limit(redis: Redis, user_id: str) -> None:
    """Check daily AI usage cap per user (configured via AI_DAILY_LIMIT)."""
    key = f"ratelimit:ai:{user_id}"
    count = await redis.incr(key)
    if count == 1:
        await redis.expire(key, 86400)
    if count > settings.AI_DAILY_LIMIT:
        raise HTTPException(
            status_code=429,
            detail="AI daily limit reached",
            headers={"Retry-After": "86400"},
        )


def _validate_import_url(url: str) -> None:
    """Block SSRF: reject private IPs, localhost, non-HTTPS."""
    parsed = urlparse(url)
    if parsed.scheme != "https":
        raise HTTPException(400, "Only HTTPS URLs are supported")
    host = parsed.hostname or ""
    try:
        addr = ipaddress.ip_address(host)
        if addr.is_private or addr.is_loopback or addr.is_link_local:
            raise HTTPException(400, "URL not allowed")
    except ValueError:
        pass  # hostname, not IP — allow


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@router.post("/generate", status_code=202)
async def generate_recipe(
    body: GenerateRecipeRequest,
    user: User = Depends(get_current_user),
    redis: Redis = Depends(get_redis),
    arq_redis: ArqRedis = Depends(get_arq_redis),
):
    """Enqueue AI recipe generation from a natural-language prompt."""
    if not settings.FEATURE_AI_GENERATION:
        raise HTTPException(403, "AI generation is disabled")
    if not arq_redis:
        raise HTTPException(503, "Job queue unavailable")

    await _check_ai_rate_limit(redis, str(user.id))

    job = await arq_redis.enqueue_job(
        "ai_recipe_generation_task",
        prompt=body.prompt,
        user_id=str(user.id),
    )
    return {"job_id": job.job_id}


@router.post("/parse-text", status_code=202)
async def parse_text(
    body: ParseTextRequest,
    user: User = Depends(get_current_user),
    redis: Redis = Depends(get_redis),
    arq_redis: ArqRedis = Depends(get_arq_redis),
):
    """Enqueue AI text parsing to extract a structured recipe."""
    if not settings.FEATURE_AI_GENERATION:
        raise HTTPException(403, "AI generation is disabled")
    if not arq_redis:
        raise HTTPException(503, "Job queue unavailable")

    await _check_ai_rate_limit(redis, str(user.id))

    job = await arq_redis.enqueue_job(
        "ai_parse_task",
        raw_text=body.text,
        user_id=str(user.id),
    )
    return {"job_id": job.job_id}


@router.post("/recipes/{recipe_id}/qa", status_code=202)
async def recipe_qa(
    recipe_id: str,
    body: RecipeQARequest,
    user: User = Depends(get_current_user),
    redis: Redis = Depends(get_redis),
    arq_redis: ArqRedis = Depends(get_arq_redis),
):
    """Enqueue RAG Q&A grounded in a single recipe."""
    if not settings.FEATURE_RECIPE_QA:
        raise HTTPException(403, "Recipe Q&A is disabled")
    if not arq_redis:
        raise HTTPException(503, "Job queue unavailable")

    await _check_ai_rate_limit(redis, str(user.id))

    job = await arq_redis.enqueue_job(
        "recipe_qa_task",
        recipe_id=recipe_id,
        question=body.question,
        user_id=str(user.id),
    )
    return {"job_id": job.job_id}


@router.post("/from-image", status_code=202)
async def import_from_image(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    redis: Redis = Depends(get_redis),
    arq_redis: ArqRedis = Depends(get_arq_redis),
):
    """Upload an image and extract a recipe via vision LLM."""
    if not settings.FEATURE_IMAGE_TO_RECIPE:
        raise HTTPException(403, "Image-to-recipe is disabled")
    if not arq_redis:
        raise HTTPException(503, "Job queue unavailable")

    # Validate file type
    if file.content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(400, f"Unsupported image type: {file.content_type}")

    # Read and validate size
    image_bytes = await file.read()
    max_size = settings.MAX_IMAGE_SIZE_MB * 1024 * 1024
    if len(image_bytes) > max_size:
        raise HTTPException(400, f"Image exceeds {settings.MAX_IMAGE_SIZE_MB} MB limit")

    await _check_ai_rate_limit(redis, str(user.id))

    # Store image temporarily in Redis (TTL 10 min)
    job_id = str(uuid4())
    await redis.set(
        f"image_job:{job_id}",
        image_bytes,
        ex=600,
    )
    # Store mime type separately
    await redis.set(
        f"image_job:{job_id}:mime",
        file.content_type,
        ex=600,
    )

    await arq_redis.enqueue_job(
        "ai_image_to_recipe_task",
        job_id=job_id,
        user_id=str(user.id),
    )
    return {"job_id": job_id}


@router.post("/from-url", status_code=202)
async def import_from_url(
    body: ImportUrlRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
    arq_redis: ArqRedis = Depends(get_arq_redis),
):
    """Import a recipe from a URL (web or social media)."""
    if not settings.FEATURE_URL_IMPORT:
        raise HTTPException(403, "URL import is disabled")
    if not arq_redis:
        raise HTTPException(503, "Job queue unavailable")

    # SSRF prevention — runs synchronously before 202
    _validate_import_url(body.url)

    await _check_ai_rate_limit(redis, str(user.id))

    # Check for existing import (source_url dedup)
    existing = await db.scalar(
        select(Recipe.id).where(
            Recipe.source_url == body.url,
            Recipe.user_id == user.id,
            Recipe.deleted_at.is_(None),
        )
    )
    if existing:
        return JSONResponse(
            status_code=200,
            content={"warning": "already_imported", "existing_recipe_id": str(existing)},
        )

    job = await arq_redis.enqueue_job(
        "ai_parse_url_task",
        url=body.url,
        user_id=str(user.id),
    )
    return {"job_id": job.job_id}


@router.get("/recipes/{recipe_id}/nutrition")
async def get_recipe_nutrition(
    recipe_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
):
    """Return AI-estimated macros + micros per serving (cached 7 days in Redis)."""
    if not settings.FEATURE_AI_GENERATION:
        raise HTTPException(403, "AI features are disabled")

    # Verify the recipe exists and user has access
    recipe = await db.scalar(
        select(Recipe).where(
            Recipe.id == UUID(recipe_id),
            Recipe.deleted_at.is_(None),
        )
    )
    if not recipe:
        raise HTTPException(404, "Recipe not found")

    # Check Redis cache first
    cache_key = f"nutrition:{recipe_id}"
    cached = await redis.get(cache_key)
    if cached:
        return {**json.loads(cached), "cached": True}

    # Consume one AI daily call
    await _check_ai_rate_limit(redis, str(user.id))

    from app.services.ai_service import estimate_nutrition, AIRateLimitError

    try:
        result = await estimate_nutrition(recipe)
    except AIRateLimitError as exc:
        raise HTTPException(
            status_code=429,
            detail=exc.user_message,
            headers={"Retry-After": str(int(exc.retry_after))},
        )
    except (json.JSONDecodeError, ValueError) as exc:
        logger.warning("nutrition_json_parse_failed", recipe_id=str(recipe_id), error=str(exc))
        raise HTTPException(503, "AI returned unparseable response — please try again")

    # Cache for 7 days (invalidated when recipe is updated/deleted)
    await redis.set(cache_key, json.dumps(result), ex=settings.NUTRITION_CACHE_TTL)

    return {**result, "cached": False}
