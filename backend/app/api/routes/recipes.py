"""Recipe CRUD route handlers.

Authentication is enforced at the route level via get_current_user.
Authorization (RLS) is enforced in the service layer.
"""

from __future__ import annotations

from uuid import UUID

import structlog
from arq import ArqRedis
from fastapi import APIRouter, Depends, Query, Response
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_arq_redis, get_current_user, get_db, get_redis
from app.cache import redis_cache
from app.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.recipe import RecipeCreate, RecipeListItem, RecipeResponse, RecipeUpdate
from app.services import recipe_service

logger = structlog.get_logger()

router = APIRouter()


@router.post("", response_model=RecipeResponse, status_code=201)
async def create_recipe(
    body: RecipeCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
    redis: Redis = Depends(get_redis),
    arq_redis: ArqRedis | None = Depends(get_arq_redis),
) -> RecipeResponse:
    """Create a new recipe."""
    recipe = await recipe_service.create(db, user.id, body)
    await redis_cache.invalidate_user_recipes(redis, user.id)

    # Enqueue embedding computation if worker is available
    if arq_redis is not None:
        try:
            await arq_redis.enqueue_job(
                "compute_embedding", recipe_id=str(recipe.id)
            )
        except Exception:
            logger.warning(
                "arq_enqueue_failed",
                task="compute_embedding",
                recipe_id=str(recipe.id),
            )

    return RecipeResponse(
        id=recipe.id,
        user_id=recipe.user_id,
        name=recipe.name,
        description=recipe.description,
        ingredients=recipe.ingredients or [],
        instructions=recipe.instructions or [],
        cuisine_type=recipe.cuisine_type,
        prep_time_minutes=recipe.prep_time_minutes,
        cook_time_minutes=recipe.cook_time_minutes,
        servings=recipe.servings,
        difficulty=recipe.difficulty,
        image_url=recipe.image_url,
        is_ai_generated=recipe.is_ai_generated,
        public_link_token=recipe.public_link_token,
        source_url=recipe.source_url,
        embedding_status=recipe.embedding_status,
        created_at=recipe.created_at,
        updated_at=recipe.updated_at,
        tags=[],
    )


@router.get("", response_model=PaginatedResponse[RecipeListItem])
async def list_recipes(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    tag: str | None = Query(None, max_length=20),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> PaginatedResponse[RecipeListItem]:
    """List the current user's recipes with pagination and optional tag filter."""
    items, total = await recipe_service.list_user_recipes(
        db, user.id, page, page_size, tag_filter=tag
    )
    total_pages = (total + page_size - 1) // page_size if total > 0 else 0
    return PaginatedResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get("/public/{token}", response_model=RecipeResponse)
async def get_public_recipe(
    token: UUID,
    db: AsyncSession = Depends(get_db),
) -> RecipeResponse:
    """Get a recipe by its public share link. No authentication required."""
    data = await recipe_service.get_public(db, token)
    return RecipeResponse(**data)


@router.get("/{recipe_id}", response_model=RecipeResponse)
async def get_recipe(
    recipe_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
    redis: Redis = Depends(get_redis),
) -> RecipeResponse:
    """Get a single recipe by ID with cache-aside pattern."""
    # Check cache first
    cached = await redis_cache.get_recipe(redis, recipe_id)
    if cached is not None:
        return RecipeResponse(**cached)

    # Cache miss: fetch from DB
    data = await recipe_service.get(db, recipe_id, user.id)

    # Set cache
    await redis_cache.set_recipe(redis, recipe_id, data)

    return RecipeResponse(**data)


@router.put("/{recipe_id}", response_model=RecipeResponse)
async def update_recipe(
    recipe_id: UUID,
    body: RecipeUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
    redis: Redis = Depends(get_redis),
    arq_redis: ArqRedis | None = Depends(get_arq_redis),
) -> RecipeResponse:
    """Update a recipe. Requires edit permission."""
    data = await recipe_service.update(db, recipe_id, user.id, body)

    # Invalidate caches
    await redis_cache.invalidate_recipe(redis, recipe_id)
    await redis_cache.invalidate_user_recipes(redis, user.id)
    await redis.delete(f"nutrition:{recipe_id}")

    # Re-enqueue embedding if text content changed
    if data.get("embedding_status") == "pending" and arq_redis is not None:
        try:
            await arq_redis.enqueue_job(
                "compute_embedding", recipe_id=str(recipe_id)
            )
        except Exception:
            logger.warning(
                "arq_enqueue_failed",
                task="compute_embedding",
                recipe_id=str(recipe_id),
            )

    return RecipeResponse(**data)


@router.delete("/{recipe_id}", status_code=204)
async def delete_recipe(
    recipe_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
    redis: Redis = Depends(get_redis),
) -> Response:
    """Soft-delete a recipe. Only the owner can delete."""
    await recipe_service.delete(db, recipe_id, user.id)

    # Invalidate caches
    await redis_cache.invalidate_recipe(redis, recipe_id)
    await redis_cache.invalidate_user_recipes(redis, user.id)
    await redis.delete(f"nutrition:{recipe_id}")

    return Response(status_code=204)


@router.post("/{recipe_id}/fork", response_model=RecipeResponse, status_code=201)
async def fork_recipe(
    recipe_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
    redis: Redis = Depends(get_redis),
    arq_redis: ArqRedis | None = Depends(get_arq_redis),
) -> RecipeResponse:
    """Fork a recipe, creating a copy owned by the current user."""
    forked = await recipe_service.fork(db, recipe_id, user.id)
    await redis_cache.invalidate_user_recipes(redis, user.id)

    # Enqueue embedding computation for the forked recipe
    if arq_redis is not None:
        try:
            await arq_redis.enqueue_job(
                "compute_embedding", recipe_id=str(forked.id)
            )
        except Exception:
            logger.warning(
                "arq_enqueue_failed",
                task="compute_embedding",
                recipe_id=str(forked.id),
            )

    return RecipeResponse(
        id=forked.id,
        user_id=forked.user_id,
        name=forked.name,
        description=forked.description,
        ingredients=forked.ingredients or [],
        instructions=forked.instructions or [],
        cuisine_type=forked.cuisine_type,
        prep_time_minutes=forked.prep_time_minutes,
        cook_time_minutes=forked.cook_time_minutes,
        servings=forked.servings,
        difficulty=forked.difficulty,
        image_url=forked.image_url,
        is_ai_generated=forked.is_ai_generated,
        public_link_token=forked.public_link_token,
        source_url=forked.source_url,
        embedding_status=forked.embedding_status,
        created_at=forked.created_at,
        updated_at=forked.updated_at,
        tags=[],
    )
