"""Pydantic v2 request/response schemas for all API endpoints."""

from app.schemas.ai import (
    AIGenerateRequest,
    AIParseRequest,
    ImportUrlRequest,
    JobResponse,
    JobStatusResponse,
    RecipeQARequest,
)
from app.schemas.auth import (
    LoginRequest,
    RefreshResponse,
    RegisterRequest,
    TokenResponse,
)
from app.schemas.common import (
    ErrorResponse,
    PaginatedResponse,
    PaginationParams,
)
from app.schemas.recipe import (
    IngredientItem,
    InstructionStep,
    RecipeCreate,
    RecipeListItem,
    RecipeResponse,
    RecipeUpdate,
)
from app.schemas.share import (
    PublicLinkResponse,
    ShareRequest,
    ShareResponse,
)
from app.schemas.user import (
    UserResponse,
    UserSearchResult,
)

__all__ = [
    # Common
    "PaginationParams",
    "PaginatedResponse",
    "ErrorResponse",
    # Auth
    "RegisterRequest",
    "LoginRequest",
    "TokenResponse",
    "RefreshResponse",
    # User
    "UserResponse",
    "UserSearchResult",
    # Recipe
    "IngredientItem",
    "InstructionStep",
    "RecipeCreate",
    "RecipeUpdate",
    "RecipeResponse",
    "RecipeListItem",
    # Share
    "ShareRequest",
    "ShareResponse",
    "PublicLinkResponse",
    # AI
    "AIGenerateRequest",
    "AIParseRequest",
    "RecipeQARequest",
    "ImportUrlRequest",
    "JobResponse",
    "JobStatusResponse",
]
