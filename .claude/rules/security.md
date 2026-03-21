---
description: Rate limiting, input validation, and role-level security rules
globs: backend/**, frontend/**/components/**, frontend/**/pages/**, frontend/**/hooks/**
alwaysApply: false
---

# Security

## Rate Limiting
- Use `slowapi` with Redis-backed counters. Per-endpoint limits defined in `caching-redis.md`.
- Apply limits at the route layer before any DB access. Return `429` with `Retry-After`.
- AI endpoints have a daily cap (`ratelimit:ai:{uuid}`, 20/day). Check before enqueuing.
- Never rate-limit by user ID on unauthenticated routes — use IP (`ratelimit:auth:{ip}`).
- **WebSocket messages:** 10/minute per user, tracked under `ratelimit:ws:{user_uuid}` (TTL 60s). Enforced inside the WebSocket hub message handler — drop the message and send an error event, do NOT close the connection.

## URL Import — SSRF Prevention

`_validate_import_url` **must run synchronously in the route handler**, before `202 Accepted` is returned. This gives the user immediate feedback on invalid URLs without waiting for a WebSocket result.

```python
# backend/app/api/routes/ai.py
@router.post("/recipes/from-url", status_code=202)
async def import_from_url(body: ImportUrlRequest, user: User = Depends(get_current_user), ...):
    _validate_import_url(body.url)   # raises HTTPException synchronously if invalid
    # --- only reach here if URL passed validation ---
    job_id = await arq_redis.enqueue_job("ai_parse_url_task", url=body.url, user_id=str(user.id))
    return {"job_id": job_id}
```

Never move this check into the worker — by then the client has already received `202`.

## Input Validation

**Server (Pydantic v2):**
- All request bodies use strict models — never `model_config = ConfigDict(extra="allow")`.
- Constrain strings with `min_length`, `max_length`, `pattern` (recipe name, email, tags).
- Strip HTML from free-text fields (description, instructions) before persistence.
- IDs must be typed `UUID`, not `str`. FastAPI coerces + validates automatically.

**Client (TypeScript):**
- Validate forms with `react-hook-form` + `zod` schemas mirroring Pydantic constraints.
- Client validation is UX only — the server is always authoritative.
- Sanitize any user-generated content rendered as HTML with `DOMPurify`.

## Role-Level Security

| Resource | `view` share | `edit` share | Owner |
|---|---|---|---|
| Own recipe | ✓ | ✓ | Full CRUD + delete |
| Shared recipe | Read-only | Read + update fields | — |
| RecipeShare grants | — | — | Owner only |
| RecipeTag (favorite/to_try/made_before) | ✓ | ✓ | ✓ |
| Recipe fork (`POST /recipes/{id}/fork`) | ✓ | ✓ | ✓ |

- **Enforce in the service layer** (`recipe_service`, `share_service`), not just route guards.
- Every DB query on user-owned data must include a `user_id` filter — never skip it.
- `public_link_token` routes are read-only to non-owners; token generation is owner-only.
- Soft-deleted recipes (`deleted_at IS NOT NULL`) return `404` to all callers including the owner.
- **RecipeTag mutations** (`POST /recipes/{id}/tags`, `DELETE /recipes/{id}/tags/{tag}`) must call `_require_access(require_edit=False)` — **not** `_require_owner`. Tags are per-user and shared users are allowed to tag recipes shared with them.
- **Recipe fork** (`POST /recipes/{id}/fork`) uses `_require_access(require_edit=False)`. Creates a new Recipe owned by `current_user.id`. Copy: name, description, ingredients, instructions, cuisine_type, times, servings, difficulty, image_url. Do NOT copy: shares, tags, public_link_token, source_url, embedding_status (reset to `pending`). Prepend `"(forked from @{original_owner.display_name}) "` to description.

## Row-Level Security Implementation

**Never fetch a recipe by ID without scoping by ownership or verified share access.**

### Two mandatory service helpers — use these everywhere

```python
from uuid import UUID
from sqlalchemy import select, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException
from app.models.recipe import Recipe
from app.models.share import RecipeShare

async def _require_owner(
    db: AsyncSession, recipe_id: UUID, user_id: UUID
) -> Recipe:
    """Use for: update, delete, share-grant, public-link generation."""
    stmt = (
        select(Recipe)
        .where(
            Recipe.id == recipe_id,
            Recipe.user_id == user_id,      # RLS: must be the owner
            Recipe.deleted_at.is_(None),
        )
    )
    recipe = (await db.execute(stmt)).scalar_one_or_none()
    if not recipe:
        raise HTTPException(status_code=404, detail="Recipe not found")
    return recipe


async def _require_access(
    db: AsyncSession, recipe_id: UUID, user_id: UUID, require_edit: bool = False
) -> tuple[Recipe, str]:
    """Use for: read, conditional edit. Returns (recipe, effective_permission)."""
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
                Recipe.user_id == user_id,      # owner path
                RecipeShare.id.is_not(None),    # shared path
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
```

### List query — always scope by owner

```python
# ✅ Correct — user_id filter is part of the WHERE clause, not post-filter
stmt = (
    select(Recipe.id, Recipe.name, Recipe.cuisine_type, Recipe.updated_at)
    .where(Recipe.user_id == user_id, Recipe.deleted_at.is_(None))
    .order_by(Recipe.updated_at.desc())
    .limit(page_size)
    .offset((page - 1) * page_size)
)
```

### Rules

- Call `_require_owner` for mutations (PUT, PATCH, DELETE, share-grant).
- Call `_require_access` for reads where the caller may be owner or shared user.
- Public-link routes (`/recipes/public/{token}`) bypass auth entirely — return only non-sensitive fields.
- **Never** use a bare `select(Recipe).where(Recipe.id == recipe_id)` in service code.
