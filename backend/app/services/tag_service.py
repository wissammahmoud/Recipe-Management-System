"""Tag service for toggling recipe tags (favorite, to_try, made_before).

Tags are per-user: shared users can tag recipes shared with them.
Uses _require_access(require_edit=False) — not _require_owner.
"""

from uuid import UUID

import structlog
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.tag import RecipeTag
from app.services.recipe_service import _require_access

logger = structlog.get_logger()

VALID_TAGS = {"favorite", "to_try", "made_before"}


async def toggle_tag(
    db: AsyncSession, user_id: UUID, recipe_id: UUID, tag: str
) -> bool:
    """Toggle a tag on a recipe. Returns True if added, False if removed.

    Uses _require_access(require_edit=False) so shared users can tag too.
    """
    if tag not in VALID_TAGS:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid tag. Must be one of: {', '.join(sorted(VALID_TAGS))}",
        )

    await _require_access(db, recipe_id, user_id, require_edit=False)

    stmt = select(RecipeTag).where(
        RecipeTag.user_id == user_id,
        RecipeTag.recipe_id == recipe_id,
        RecipeTag.tag == tag,
    )
    result = await db.execute(stmt)
    existing = result.scalar_one_or_none()

    if existing:
        await db.delete(existing)
        await db.commit()
        logger.info(
            "tag_removed",
            user_id=str(user_id),
            recipe_id=str(recipe_id),
            tag=tag,
        )
        return False

    new_tag = RecipeTag(user_id=user_id, recipe_id=recipe_id, tag=tag)
    db.add(new_tag)
    await db.commit()
    logger.info(
        "tag_added",
        user_id=str(user_id),
        recipe_id=str(recipe_id),
        tag=tag,
    )
    return True


async def get_tags(
    db: AsyncSession, user_id: UUID, recipe_id: UUID
) -> list[str]:
    """Get all tags for a recipe for this user."""
    stmt = select(RecipeTag.tag).where(
        RecipeTag.user_id == user_id,
        RecipeTag.recipe_id == recipe_id,
    )
    result = await db.execute(stmt)
    return [row[0] for row in result.all()]


async def remove_tag(
    db: AsyncSession, user_id: UUID, recipe_id: UUID, tag: str
) -> None:
    """Remove a specific tag. Uses _require_access(require_edit=False)."""
    if tag not in VALID_TAGS:
        raise HTTPException(status_code=400, detail="Invalid tag")

    await _require_access(db, recipe_id, user_id, require_edit=False)

    stmt = select(RecipeTag).where(
        RecipeTag.user_id == user_id,
        RecipeTag.recipe_id == recipe_id,
        RecipeTag.tag == tag,
    )
    result = await db.execute(stmt)
    existing = result.scalar_one_or_none()

    if not existing:
        raise HTTPException(status_code=404, detail="Tag not found")

    await db.delete(existing)
    await db.commit()
    logger.info(
        "tag_removed",
        user_id=str(user_id),
        recipe_id=str(recipe_id),
        tag=tag,
    )
