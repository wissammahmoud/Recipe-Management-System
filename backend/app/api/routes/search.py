"""Search route handlers."""

from fastapi import APIRouter, Depends, Query
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db, get_redis
from app.models.user import User
from app.schemas.search import SearchResponse
from app.services import search_service

router = APIRouter()


@router.get("/search", response_model=SearchResponse)
async def search_recipes(
    q: str = Query(..., min_length=1, max_length=200),
    cuisine: str | None = Query(None, max_length=50),
    difficulty: str | None = Query(None, pattern="^(easy|medium|hard)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
    redis: Redis = Depends(get_redis),
) -> SearchResponse:
    """Hybrid search: PG full-text + Milvus ANN + RRF merge."""
    items, total = await search_service.hybrid_search(
        db=db,
        redis=redis,
        query=q,
        user_id=user.id,
        page=page,
        page_size=page_size,
        cuisine_filter=cuisine,
        difficulty_filter=difficulty,
    )
    total_pages = (total + page_size - 1) // page_size
    return SearchResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )
