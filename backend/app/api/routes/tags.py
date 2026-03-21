"""Tag route handlers for toggling recipe tags (favorite, to_try, made_before)."""

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db, get_redis
from app.cache import redis_cache
from app.models.user import User
from app.services import tag_service

router = APIRouter()


class TagRequest(BaseModel):
    tag: Literal["favorite", "to_try", "made_before"]


class TagResponse(BaseModel):
    tags: list[str]
    toggled: str
    added: bool


@router.post("/recipes/{recipe_id}/tags", response_model=TagResponse)
async def toggle_tag(
    recipe_id: UUID,
    body: TagRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
    redis: Redis = Depends(get_redis),
):
    """Toggle a tag on a recipe. Returns updated tag list."""
    added = await tag_service.toggle_tag(db, user.id, recipe_id, body.tag)
    tags = await tag_service.get_tags(db, user.id, recipe_id)
    await redis_cache.invalidate_recipe(redis, recipe_id)
    return TagResponse(tags=tags, toggled=body.tag, added=added)


@router.get("/recipes/{recipe_id}/tags", response_model=list[str])
async def get_tags(
    recipe_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Get user's tags for a recipe."""
    return await tag_service.get_tags(db, user.id, recipe_id)


@router.delete("/recipes/{recipe_id}/tags/{tag}", status_code=204)
async def remove_tag(
    recipe_id: UUID,
    tag: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
    redis: Redis = Depends(get_redis),
):
    """Remove a specific tag from a recipe."""
    await tag_service.remove_tag(db, user.id, recipe_id, tag)
    await redis_cache.invalidate_recipe(redis, recipe_id)
