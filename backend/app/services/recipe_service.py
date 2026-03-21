"""Recipe CRUD service with Row-Level Security (RLS) enforcement.

All recipe access goes through _require_owner or _require_access to ensure
users can only see/modify recipes they own or have been shared with.
"""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID

import structlog
from fastapi import HTTPException
from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.recipe import Recipe
from app.models.share import RecipeShare
from app.models.tag import RecipeTag
from app.models.user import User
from app.schemas.recipe import RecipeCreate, RecipeUpdate

logger = structlog.get_logger()


# ---------------------------------------------------------------------------
# RLS helpers
# ---------------------------------------------------------------------------


async def _require_owner(
    db: AsyncSession, recipe_id: UUID, user_id: UUID
) -> Recipe:
    """Require the caller to be the recipe owner.

    Use for: update, delete, share-grant, public-link generation.
    Raises 404 if not found or not owned by user.
    """
    stmt = select(Recipe).where(
        Recipe.id == recipe_id,
        Recipe.user_id == user_id,
        Recipe.deleted_at.is_(None),
    )
    recipe = (await db.execute(stmt)).scalar_one_or_none()
    if not recipe:
        raise HTTPException(status_code=404, detail="Recipe not found")
    return recipe


async def _require_access(
    db: AsyncSession,
    recipe_id: UUID,
    user_id: UUID,
    require_edit: bool = False,
) -> tuple[Recipe, str]:
    """Require the caller to be owner or have an active share.

    Returns (recipe, effective_permission) where effective_permission is
    'edit' for owners and the share permission for shared users.
    Raises 404 if no access, 403 if require_edit but only view permission.
    """
    stmt = (
        select(Recipe, RecipeShare.permission)
        .outerjoin(
            RecipeShare,
            and_(
                RecipeShare.recipe_id == Recipe.id,
                RecipeShare.shared_with_user_id == user_id,
                RecipeShare.revoked_at.is_(None),
            ),
        )
        .where(
            Recipe.id == recipe_id,
            Recipe.deleted_at.is_(None),
            or_(
                Recipe.user_id == user_id,
                RecipeShare.id.is_not(None),
            ),
        )
    )
    row = (await db.execute(stmt)).first()
    if not row:
        raise HTTPException(status_code=404, detail="Recipe not found")

    recipe, share_permission = row
    effective = "edit" if recipe.user_id == user_id else share_permission
    if require_edit and effective != "edit":
        raise HTTPException(status_code=403, detail="Edit access required")
    return recipe, effective


async def _get_recipe_tags(
    db: AsyncSession, recipe_id: UUID, user_id: UUID
) -> list[str]:
    """Get tag strings for a specific recipe for this user."""
    stmt = select(RecipeTag.tag).where(
        RecipeTag.recipe_id == recipe_id,
        RecipeTag.user_id == user_id,
    )
    result = await db.execute(stmt)
    return list(result.scalars().all())


# ---------------------------------------------------------------------------
# Serialization helpers
# ---------------------------------------------------------------------------


def _recipe_to_dict(recipe: Recipe, tags: list[str]) -> dict:
    """Full recipe dict matching RecipeResponse schema."""
    return {
        "id": recipe.id,
        "user_id": recipe.user_id,
        "name": recipe.name,
        "description": recipe.description,
        "ingredients": recipe.ingredients or [],
        "instructions": recipe.instructions or [],
        "cuisine_type": recipe.cuisine_type,
        "prep_time_minutes": recipe.prep_time_minutes,
        "cook_time_minutes": recipe.cook_time_minutes,
        "servings": recipe.servings,
        "difficulty": recipe.difficulty,
        "image_url": recipe.image_url,
        "is_ai_generated": recipe.is_ai_generated,
        "public_link_token": recipe.public_link_token,
        "source_url": recipe.source_url,
        "embedding_status": recipe.embedding_status,
        "created_at": recipe.created_at,
        "updated_at": recipe.updated_at,
        "tags": tags,
    }


def _recipe_list_to_dict(recipe: Recipe, tags: list[str]) -> dict:
    """Lightweight recipe dict matching RecipeListItem schema."""
    return {
        "id": recipe.id,
        "name": recipe.name,
        "description": recipe.description,
        "cuisine_type": recipe.cuisine_type,
        "difficulty": recipe.difficulty,
        "prep_time_minutes": recipe.prep_time_minutes,
        "cook_time_minutes": recipe.cook_time_minutes,
        "servings": recipe.servings,
        "image_url": recipe.image_url,
        "is_ai_generated": recipe.is_ai_generated,
        "updated_at": recipe.updated_at,
        "tags": tags,
    }


# ---------------------------------------------------------------------------
# CRUD functions
# ---------------------------------------------------------------------------


async def create(
    db: AsyncSession, user_id: UUID, body: RecipeCreate
) -> Recipe:
    """Create a new recipe owned by user_id.

    Converts Pydantic ingredient/instruction models to dicts for JSONB storage.
    Sets embedding_status to 'pending' for background embedding computation.
    """
    recipe = Recipe(
        user_id=user_id,
        name=body.name,
        description=body.description,
        ingredients=[item.model_dump() for item in body.ingredients],
        instructions=[step.model_dump() for step in body.instructions],
        cuisine_type=body.cuisine_type,
        prep_time_minutes=body.prep_time_minutes,
        cook_time_minutes=body.cook_time_minutes,
        servings=body.servings,
        difficulty=body.difficulty,
        image_url=body.image_url,
        embedding_status="pending",
    )
    db.add(recipe)
    await db.commit()
    await db.refresh(recipe)
    logger.info("recipe_created", recipe_id=str(recipe.id), user_id=str(user_id))
    return recipe


async def get(
    db: AsyncSession, recipe_id: UUID, user_id: UUID
) -> dict:
    """Get a single recipe with RLS enforcement.

    Returns a full recipe dict with tags populated.
    """
    recipe, _ = await _require_access(db, recipe_id, user_id)
    tags = await _get_recipe_tags(db, recipe_id, user_id)
    return _recipe_to_dict(recipe, tags)


async def list_user_recipes(
    db: AsyncSession,
    user_id: UUID,
    page: int,
    page_size: int,
    tag_filter: str | None = None,
) -> tuple[list[dict], int]:
    """List recipes owned by user_id with pagination and optional tag filter.

    Returns (items, total_count).
    """
    # Base conditions
    conditions = [Recipe.user_id == user_id, Recipe.deleted_at.is_(None)]

    # Build count query
    count_stmt = select(func.count(Recipe.id)).where(*conditions)

    # Build data query
    data_stmt = select(Recipe).where(*conditions)

    # Apply tag filter via join
    if tag_filter:
        count_stmt = count_stmt.join(
            RecipeTag,
            and_(
                RecipeTag.recipe_id == Recipe.id,
                RecipeTag.user_id == user_id,
                RecipeTag.tag == tag_filter,
            ),
        )
        data_stmt = data_stmt.join(
            RecipeTag,
            and_(
                RecipeTag.recipe_id == Recipe.id,
                RecipeTag.user_id == user_id,
                RecipeTag.tag == tag_filter,
            ),
        )

    total = (await db.execute(count_stmt)).scalar() or 0

    data_stmt = (
        data_stmt.order_by(Recipe.updated_at.desc())
        .limit(page_size)
        .offset((page - 1) * page_size)
    )
    result = await db.execute(data_stmt)
    recipes = list(result.scalars().all())

    # Fetch tags for each recipe
    items = []
    for recipe in recipes:
        tags = await _get_recipe_tags(db, recipe.id, user_id)
        items.append(_recipe_list_to_dict(recipe, tags))

    return items, total


async def update(
    db: AsyncSession, recipe_id: UUID, user_id: UUID, body: RecipeUpdate
) -> dict:
    """Update a recipe with RLS enforcement (requires edit permission).

    Only applies fields that were explicitly set in the request body.
    If text content changed (name, description, ingredients, instructions),
    resets embedding_status to 'pending' for re-embedding.
    """
    recipe, _ = await _require_access(db, recipe_id, user_id, require_edit=True)
    update_data = body.model_dump(exclude_unset=True)

    if not update_data:
        logger.warning("recipe_update_empty", recipe_id=str(recipe_id), user_id=str(user_id))

    # Track if text content changed (needs re-embedding)
    text_fields = {"name", "description", "ingredients", "instructions"}
    text_changed = bool(text_fields & set(update_data.keys()))

    for field, value in update_data.items():
        if field == "ingredients" and value is not None:
            value = [item.model_dump() for item in body.ingredients]
        elif field == "instructions" and value is not None:
            value = [step.model_dump() for step in body.instructions]
        setattr(recipe, field, value)

    if text_changed:
        recipe.embedding_status = "pending"

    await db.commit()
    await db.refresh(recipe)

    tags = await _get_recipe_tags(db, recipe_id, user_id)
    logger.info(
        "recipe_updated",
        recipe_id=str(recipe_id),
        user_id=str(user_id),
        fields_changed=list(update_data.keys()),
    )
    return _recipe_to_dict(recipe, tags)


async def delete(
    db: AsyncSession, recipe_id: UUID, user_id: UUID
) -> None:
    """Soft-delete a recipe. Only the owner can delete."""
    recipe = await _require_owner(db, recipe_id, user_id)
    recipe.deleted_at = datetime.now(timezone.utc).replace(tzinfo=None)
    await db.commit()
    logger.info("recipe_deleted", recipe_id=str(recipe_id), user_id=str(user_id))


async def get_public(db: AsyncSession, token: UUID) -> dict:
    """Get a recipe by its public link token. No authentication required.

    Returns a recipe dict without tags (public view).
    """
    stmt = select(Recipe).where(
        Recipe.public_link_token == token,
        Recipe.deleted_at.is_(None),
    )
    recipe = (await db.execute(stmt)).scalar_one_or_none()
    if not recipe:
        raise HTTPException(status_code=404, detail="Recipe not found")
    return _recipe_to_dict(recipe, tags=[])


async def fork(
    db: AsyncSession, recipe_id: UUID, user_id: UUID
) -> Recipe:
    """Fork a recipe, creating a copy owned by the current user.

    Requires at least view access to the original recipe.
    Copies content fields but not shares, tags, public_link_token, or source_url.
    Prepends fork attribution to the description.
    """
    recipe, _ = await _require_access(db, recipe_id, user_id, require_edit=False)

    # Fetch the original owner's display_name for attribution
    stmt = select(User.display_name).where(User.id == recipe.user_id)
    owner_name = (await db.execute(stmt)).scalar_one_or_none() or "Unknown"

    description = recipe.description or ""
    description = f"(forked from @{owner_name}) {description}"

    forked = Recipe(
        user_id=user_id,
        name=recipe.name,
        description=description,
        ingredients=recipe.ingredients,
        instructions=recipe.instructions,
        cuisine_type=recipe.cuisine_type,
        prep_time_minutes=recipe.prep_time_minutes,
        cook_time_minutes=recipe.cook_time_minutes,
        servings=recipe.servings,
        difficulty=recipe.difficulty,
        image_url=recipe.image_url,
        is_ai_generated=recipe.is_ai_generated,
        embedding_status="pending",
    )
    db.add(forked)
    await db.commit()
    await db.refresh(forked)
    logger.info(
        "recipe_forked",
        original_id=str(recipe_id),
        forked_id=str(forked.id),
        user_id=str(user_id),
    )
    return forked
