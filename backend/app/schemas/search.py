"""Search request/response schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field


class SearchResultItem(BaseModel):
    """A single search result with recipe metadata and relevance score."""

    id: str
    name: str
    description: str | None = None
    cuisine_type: str | None = None
    difficulty: str | None = None
    prep_time_minutes: int | None = None
    cook_time_minutes: int | None = None
    servings: int | None = None
    image_url: str | None = None
    is_ai_generated: bool = False
    updated_at: str | None = None
    tags: list[str] = []
    rrf_score: float | None = None


class SearchResponse(BaseModel):
    """Paginated search response."""

    items: list[SearchResultItem]
    total: int
    page: int
    page_size: int
    total_pages: int
