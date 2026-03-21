"""Share route handlers — recipe sharing, public links, and user search."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db, get_redis
from app.cache.redis_cache import invalidate_recipe
from app.models.user import User
from app.schemas.common import PaginatedResponse, PaginationParams
from app.schemas.share import PublicLinkResponse, ShareRequest, ShareResponse
from app.schemas.user import UserSearchResult
from app.services import share_service
from app.services.event_service import notify_recipe_shared, notify_share_revoked

router = APIRouter()


@router.post(
    "/recipes/{recipe_id}/shares",
    response_model=ShareResponse,
    status_code=201,
)
async def share_recipe(
    recipe_id: UUID,
    body: ShareRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
    redis=Depends(get_redis),
):
    """Share a recipe with another user by email."""
    share = await share_service.share_recipe(
        db,
        recipe_id,
        user.id,
        body.shared_with_email,
        body.permission,
    )
    await invalidate_recipe(redis, recipe_id)
    await notify_recipe_shared(
        redis, share.shared_with_user_id, recipe_id, user.id, body.permission
    )
    return share


@router.get(
    "/recipes/{recipe_id}/shares",
    response_model=list[ShareResponse],
)
async def list_shares(
    recipe_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """List active shares for a recipe. Owner only."""
    return await share_service.list_shares(db, recipe_id, user.id)


@router.delete("/shares/{share_id}", status_code=204)
async def revoke_share(
    share_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
    redis=Depends(get_redis),
):
    """Revoke a share."""
    # Load share before revoking to get recipient info for notification
    share = await share_service.get_share_for_revocation(db, share_id, user.id)
    await share_service.revoke_share(db, share_id, user.id)
    if share:
        await notify_share_revoked(redis, share.shared_with_user_id, share.recipe_id)


@router.get("/shared-with-me")
async def shared_with_me(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
    pagination: PaginationParams = Depends(),
):
    """List recipes shared with the current user."""
    items, total = await share_service.list_shared_with_me(
        db, user.id, pagination.page, pagination.page_size
    )
    total_pages = (total + pagination.page_size - 1) // pagination.page_size
    return {
        "items": items,
        "total": total,
        "page": pagination.page,
        "page_size": pagination.page_size,
        "total_pages": total_pages,
    }


@router.post(
    "/recipes/{recipe_id}/public-link",
    response_model=PublicLinkResponse,
)
async def generate_public_link(
    recipe_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Generate a public link for a recipe. Owner only."""
    token = await share_service.generate_public_link(db, recipe_id, user.id)
    return PublicLinkResponse(
        public_url=f"/recipes/public/{token}",
        token=token,
    )


@router.delete("/recipes/{recipe_id}/public-link", status_code=204)
async def revoke_public_link(
    recipe_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Revoke a recipe's public link. Owner only."""
    await share_service.revoke_public_link(db, recipe_id, user.id)


@router.get("/users/search", response_model=list[UserSearchResult])
async def search_users(
    q: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Search users by email or display name for share autocomplete."""
    if len(q) < 2:
        return []
    return await share_service.search_users(db, q, user.id)
