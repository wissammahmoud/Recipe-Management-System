"""Recipe sharing service with RLS enforcement.

Handles share grants/revocations, public link generation, and user search
for share autocomplete.
"""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID, uuid4

import structlog
from fastapi import HTTPException
from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.recipe import Recipe
from app.models.share import RecipeShare
from app.models.user import User
from app.services.recipe_service import _require_owner

logger = structlog.get_logger()


async def share_recipe(
    db: AsyncSession,
    recipe_id: UUID,
    owner_id: UUID,
    shared_with_email: str,
    permission: str,
) -> RecipeShare:
    """Share a recipe with another user by email.

    Only the recipe owner can grant shares. If an active share already
    exists for the same recipient, the permission is updated instead
    of creating a duplicate.
    """
    await _require_owner(db, recipe_id, owner_id)

    # Look up recipient by email
    stmt = select(User).where(User.email == shared_with_email)
    recipient = (await db.execute(stmt)).scalar_one_or_none()
    if not recipient:
        raise HTTPException(status_code=404, detail="User not found")

    if recipient.id == owner_id:
        raise HTTPException(status_code=400, detail="Cannot share with yourself")

    # Check for existing active share
    stmt = select(RecipeShare).where(
        RecipeShare.recipe_id == recipe_id,
        RecipeShare.shared_with_user_id == recipient.id,
        RecipeShare.revoked_at.is_(None),
    )
    existing = (await db.execute(stmt)).scalar_one_or_none()
    if existing:
        existing.permission = permission
        await db.commit()
        await db.refresh(existing)
        logger.info(
            "share_updated",
            recipe_id=str(recipe_id),
            shared_with=str(recipient.id),
            permission=permission,
        )
        return existing

    share = RecipeShare(
        recipe_id=recipe_id,
        shared_by_user_id=owner_id,
        shared_with_user_id=recipient.id,
        permission=permission,
    )
    db.add(share)
    await db.commit()
    await db.refresh(share)
    logger.info(
        "recipe_shared",
        recipe_id=str(recipe_id),
        shared_with=str(recipient.id),
        permission=permission,
    )
    return share


async def get_share_for_revocation(
    db: AsyncSession, share_id: UUID, owner_id: UUID
) -> RecipeShare | None:
    """Load a share for notification before revocation."""
    stmt = (
        select(RecipeShare)
        .join(Recipe, Recipe.id == RecipeShare.recipe_id)
        .where(
            RecipeShare.id == share_id,
            Recipe.user_id == owner_id,
            RecipeShare.revoked_at.is_(None),
        )
    )
    return (await db.execute(stmt)).scalar_one_or_none()


async def revoke_share(
    db: AsyncSession, share_id: UUID, owner_id: UUID
) -> None:
    """Revoke a share. Only the recipe owner can revoke."""
    stmt = (
        select(RecipeShare)
        .join(Recipe, Recipe.id == RecipeShare.recipe_id)
        .where(
            RecipeShare.id == share_id,
            Recipe.user_id == owner_id,
            RecipeShare.revoked_at.is_(None),
        )
    )
    share = (await db.execute(stmt)).scalar_one_or_none()
    if not share:
        raise HTTPException(status_code=404, detail="Share not found")

    share.revoked_at = datetime.now(timezone.utc)
    await db.commit()
    logger.info("share_revoked", share_id=str(share_id), owner_id=str(owner_id))


async def list_shares(
    db: AsyncSession, recipe_id: UUID, owner_id: UUID
) -> list[RecipeShare]:
    """List active shares for a recipe. Owner only."""
    await _require_owner(db, recipe_id, owner_id)

    stmt = select(RecipeShare).where(
        RecipeShare.recipe_id == recipe_id,
        RecipeShare.revoked_at.is_(None),
    )
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def list_shared_with_me(
    db: AsyncSession, user_id: UUID, page: int, page_size: int
) -> tuple[list[dict], int]:
    """List recipes shared with the current user, paginated."""
    conditions = [
        RecipeShare.shared_with_user_id == user_id,
        RecipeShare.revoked_at.is_(None),
        Recipe.deleted_at.is_(None),
    ]

    count_stmt = (
        select(func.count(RecipeShare.id))
        .join(Recipe, Recipe.id == RecipeShare.recipe_id)
        .where(*conditions)
    )
    total = (await db.execute(count_stmt)).scalar() or 0

    data_stmt = (
        select(
            Recipe.id,
            Recipe.name,
            Recipe.description,
            Recipe.cuisine_type,
            Recipe.difficulty,
            Recipe.prep_time_minutes,
            Recipe.cook_time_minutes,
            Recipe.servings,
            Recipe.image_url,
            Recipe.is_ai_generated,
            Recipe.updated_at,
            RecipeShare.permission,
            RecipeShare.shared_by_user_id,
        )
        .join(Recipe, Recipe.id == RecipeShare.recipe_id)
        .where(*conditions)
        .order_by(RecipeShare.created_at.desc())
        .limit(page_size)
        .offset((page - 1) * page_size)
    )
    result = await db.execute(data_stmt)
    rows = result.all()

    items = [
        {
            "id": row.id,
            "name": row.name,
            "description": row.description,
            "cuisine_type": row.cuisine_type,
            "difficulty": row.difficulty,
            "prep_time_minutes": row.prep_time_minutes,
            "cook_time_minutes": row.cook_time_minutes,
            "servings": row.servings,
            "image_url": row.image_url,
            "is_ai_generated": row.is_ai_generated,
            "updated_at": row.updated_at,
            "permission": row.permission,
            "shared_by_user_id": row.shared_by_user_id,
            "tags": [],
        }
        for row in rows
    ]
    return items, total


async def generate_public_link(
    db: AsyncSession, recipe_id: UUID, owner_id: UUID
) -> UUID:
    """Generate or return existing public link token. Owner only."""
    if not settings.FEATURE_PUBLIC_SHARING:
        raise HTTPException(status_code=403, detail="Public sharing is disabled")

    recipe = await _require_owner(db, recipe_id, owner_id)

    if recipe.public_link_token:
        return recipe.public_link_token

    token = uuid4()
    recipe.public_link_token = token
    await db.commit()
    logger.info("public_link_generated", recipe_id=str(recipe_id))
    return token


async def revoke_public_link(
    db: AsyncSession, recipe_id: UUID, owner_id: UUID
) -> None:
    """Remove public link. Owner only."""
    recipe = await _require_owner(db, recipe_id, owner_id)
    recipe.public_link_token = None
    await db.commit()
    logger.info("public_link_revoked", recipe_id=str(recipe_id))


async def search_users(
    db: AsyncSession, query: str, current_user_id: UUID, limit: int = 10
) -> list[dict]:
    """Search users by email or display_name for share autocomplete.

    Excludes the current user from results.
    """
    pattern = f"%{query}%"
    stmt = (
        select(User.id, User.display_name, User.email)
        .where(
            User.id != current_user_id,
            or_(
                User.email.ilike(pattern),
                User.display_name.ilike(pattern),
            ),
        )
        .limit(limit)
    )
    result = await db.execute(stmt)
    rows = result.all()
    return [
        {"id": row.id, "display_name": row.display_name, "email": row.email}
        for row in rows
    ]
