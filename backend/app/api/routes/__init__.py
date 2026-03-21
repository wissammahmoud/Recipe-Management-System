"""API router aggregating all route modules."""

from fastapi import APIRouter

api_router = APIRouter()

# Import and include route modules
from app.api.routes import auth  # noqa: E402

api_router.include_router(auth.router, prefix="/auth", tags=["auth"])

from app.api.routes import recipes  # noqa: E402

api_router.include_router(recipes.router, prefix="/recipes", tags=["recipes"])

from app.api.routes import tags  # noqa: E402

api_router.include_router(tags.router, tags=["tags"])

from app.api.routes import share  # noqa: E402

api_router.include_router(share.router, tags=["sharing"])

from app.api.routes import search  # noqa: E402

api_router.include_router(search.router, tags=["search"])

from app.api.routes import ai  # noqa: E402

api_router.include_router(ai.router, tags=["ai"])
