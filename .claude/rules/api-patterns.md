---
description: API versioning, pagination, and CORS patterns
globs: backend/**/api/**, backend/**/routes/**
---

# API Patterns

## Versioning

All routes prefixed with `/api/v1/`. Use `app.include_router(api_router, prefix="/api/v1")`.

## Pagination

All list endpoints use offset-based pagination:

```python
class PaginationParams(BaseModel):
    page: int = Field(1, ge=1)
    page_size: int = Field(20, ge=1, le=100)

class PaginatedResponse(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int
    total_pages: int
```

Response: `{"items": [...], "total": 142, "page": 1, "page_size": 20, "total_pages": 8}`

## CORS

Explicit origin allowlist — never use wildcard with credentials:

```python
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.FRONTEND_URL],  # from .env
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)
```

`FRONTEND_URL` must come from `.env` / `config.py` `BaseSettings`. Do NOT hardcode origins.

## Authorization Separation

Route handlers are responsible for **authentication only** (is the user logged in? → `get_current_user`).
Service methods are responsible for **authorization** (can this user act on this resource? → `_require_owner` / `_require_access`).

```python
# ✅ Correct — route checks auth, service checks authorization
@router.get("/recipes/{recipe_id}", response_model=RecipeResponse)
async def get_recipe(
    recipe_id: UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),  # authentication only
):
    return await recipe_service.get(db, recipe_id, user.id)  # RLS enforced inside

# ❌ Wrong — authorization logic leaking into the route
@router.get("/recipes/{recipe_id}", response_model=RecipeResponse)
async def get_recipe(recipe_id: UUID, user: User = Depends(get_current_user)):
    recipe = await db.get(Recipe, recipe_id)
    if recipe.user_id != user.id:          # ← belongs in service, not here
        raise HTTPException(status_code=403)
    return recipe
```
