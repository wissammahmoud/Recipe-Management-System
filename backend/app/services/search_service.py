"""Hybrid search: PG full-text + Milvus ANN + Reciprocal Rank Fusion."""

import asyncio
from uuid import UUID

import structlog
from sqlalchemy import select, func, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.cache import redis_cache
from app.models.recipe import Recipe
from app.models.share import RecipeShare
from app.vector.embeddings import embed
from app.vector.milvus_client import search_similar

logger = structlog.get_logger()

# RRF constant (standard value from the RRF paper)
_RRF_K = 60


async def hybrid_search(
    db: AsyncSession,
    redis,
    query: str,
    user_id: UUID,
    page: int = 1,
    page_size: int = 20,
    cuisine_filter: str | None = None,
    difficulty_filter: str | None = None,
) -> tuple[list[dict], int]:
    """Run hybrid search combining PG full-text and Milvus ANN results.

    Falls back to PG-only if Milvus is disabled or down.
    Caches final results under search:{sha256(query+filters)} (TTL 5 min).

    Time complexity: O(n log n) where n = max(pg_results, milvus_results)
    due to the RRF sort step.
    """
    # Check cache first
    filters = {"cuisine": cuisine_filter, "difficulty": difficulty_filter}
    cached = await redis_cache.get_search(redis, query, filters)
    if cached:
        total = len(cached)
        start = (page - 1) * page_size
        return cached[start : start + page_size], total

    # Run PG full-text search
    pg_task = asyncio.create_task(
        _pg_fulltext_search(
            db, query, user_id, cuisine_filter, difficulty_filter
        )
    )

    milvus_results: list[dict] = []
    if settings.FEATURE_MILVUS_SEARCH:
        try:
            # Get query vector (HyDE or direct)
            if settings.FEATURE_HYDE_SEARCH:
                query_vector = await _get_hyde_vector(redis, query)
            else:
                query_vector = await embed(query)

            milvus_results = await search_similar(
                query_vector,
                top_k=50,
                cuisine_filter=cuisine_filter,
            )
        except Exception as exc:
            logger.warning(
                "milvus_search_failed_fallback_pg",
                error=str(exc),
                query=query,
            )

    pg_results = await pg_task

    # Merge via Reciprocal Rank Fusion
    merged = _rrf_merge(pg_results, milvus_results)

    # Apply difficulty filter post-merge (Milvus doesn't filter by difficulty)
    if difficulty_filter:
        merged = [
            r for r in merged if r.get("difficulty") == difficulty_filter
        ]

    # Cache full merged results
    await redis_cache.set_search(redis, query, filters, merged)

    total = len(merged)
    start = (page - 1) * page_size
    return merged[start : start + page_size], total


async def _get_hyde_vector(redis, query: str) -> list[float]:
    """Get HyDE-expanded vector with Redis caching and graceful fallback."""
    cached = await redis_cache.get_hyde_vector(redis, query)
    if cached:
        return cached

    try:
        vector = await hyde_embed(query)
    except Exception:
        logger.warning("hyde_failed_direct_embed", query=query)
        vector = await embed(query)

    await redis_cache.set_hyde_vector(redis, query, vector)
    return vector


async def hyde_embed(query: str) -> list[float]:
    """Generate a hypothetical recipe snippet, then embed it for ANN search.

    Uses the shared AI client from ai_service to expand a vague query into
    a concrete recipe description, then embeds that with RecipeBERT.
    Falls back to direct embed(query) on any failure (caller handles).
    """
    from app.services.ai_service import client

    response = await client.chat.completions.create(
        model=settings.AI_MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a recipe writer. Given a description, write a short "
                    "2-3 sentence recipe summary (name, main ingredients, key "
                    "technique). Be specific and food-domain accurate."
                ),
            },
            {
                "role": "user",
                "content": f"Write a recipe summary for: {query}",
            },
        ],
        max_tokens=100,
        timeout=float(settings.AI_REQUEST_TIMEOUT),
    )
    hypothetical_text = response.choices[0].message.content
    return await embed(hypothetical_text)


async def _pg_fulltext_search(
    db: AsyncSession,
    query: str,
    user_id: UUID,
    cuisine_filter: str | None = None,
    difficulty_filter: str | None = None,
) -> list[dict]:
    """PostgreSQL full-text search using plainto_tsquery.

    Searches recipes owned by or shared with the user.
    Returns list of dicts with recipe_uuid and recipe metadata.

    Time complexity: O(n) where n = number of matching rows (PG handles
    the GIN index lookup in O(log n) for the tsvector match).
    """
    ts_query = func.plainto_tsquery("english", query)

    # Build search vector from text columns
    search_vector = func.to_tsvector(
        "english",
        func.coalesce(Recipe.name, "")
        + " "
        + func.coalesce(Recipe.description, "")
        + " "
        + func.coalesce(Recipe.cuisine_type, ""),
    )
    rank = func.ts_rank(search_vector, ts_query)

    # Base conditions: match query, not deleted, accessible by user
    conditions = [
        search_vector.op("@@")(ts_query),
        Recipe.deleted_at.is_(None),
        or_(
            Recipe.user_id == user_id,
            RecipeShare.id.is_not(None),
        ),
    ]

    if cuisine_filter:
        conditions.append(Recipe.cuisine_type == cuisine_filter)
    if difficulty_filter:
        conditions.append(Recipe.difficulty == difficulty_filter)

    stmt = (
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
            rank.label("rank"),
        )
        .outerjoin(
            RecipeShare,
            and_(
                RecipeShare.recipe_id == Recipe.id,
                RecipeShare.shared_with_user_id == user_id,
                RecipeShare.revoked_at.is_(None),
            ),
        )
        .where(*conditions)
        .order_by(rank.desc())
        .limit(50)
    )

    result = await db.execute(stmt)
    rows = result.all()

    return [
        {
            "recipe_uuid": str(row.id),
            "rank": float(row.rank) if row.rank else 0.0,
            "id": str(row.id),
            "name": row.name,
            "description": row.description,
            "cuisine_type": row.cuisine_type,
            "difficulty": row.difficulty,
            "prep_time_minutes": row.prep_time_minutes,
            "cook_time_minutes": row.cook_time_minutes,
            "servings": row.servings,
            "image_url": row.image_url,
            "is_ai_generated": row.is_ai_generated,
            "updated_at": row.updated_at.isoformat() if row.updated_at else None,
            "tags": [],
        }
        for row in rows
    ]


def _rrf_merge(
    pg_results: list[dict],
    milvus_results: list[dict],
) -> list[dict]:
    """Reciprocal Rank Fusion merge of PG and Milvus results.

    RRF score = sum(1 / (k + rank_position)) across all result lists.
    k = 60 (standard constant from the original RRF paper).

    Time complexity: O(n log n) where n = total unique results (sort step).
    """
    scores: dict[str, float] = {}
    recipe_data: dict[str, dict] = {}

    # Score PG results by rank position
    for rank_pos, result in enumerate(pg_results):
        uuid_str = result["recipe_uuid"]
        scores[uuid_str] = scores.get(uuid_str, 0) + 1.0 / (_RRF_K + rank_pos + 1)
        recipe_data[uuid_str] = result

    # Score Milvus results by rank position
    for rank_pos, result in enumerate(milvus_results):
        uuid_str = str(result["recipe_uuid"])
        scores[uuid_str] = scores.get(uuid_str, 0) + 1.0 / (_RRF_K + rank_pos + 1)
        # Milvus results lack full recipe data; PG data takes priority

    # Sort by RRF score descending
    sorted_uuids = sorted(scores.keys(), key=lambda u: scores[u], reverse=True)

    # Build final results — only include recipes with full data from PG
    merged = []
    for uuid_str in sorted_uuids:
        if uuid_str in recipe_data:
            data = recipe_data[uuid_str].copy()
            data["rrf_score"] = scores[uuid_str]
            merged.append(data)

    return merged
