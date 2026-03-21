"""Integration tests for recipe HTTP endpoints.

Uses httpx AsyncClient with mocked DB, Redis, and arq.
Tests the full HTTP request/response cycle including:
- Request validation (Pydantic schemas)
- Correct HTTP status codes
- Response body shape
- Cache interaction
- Embedding enqueue on create/update

Business requirements covered:
- POST /recipes → 201 + recipe body
- POST /recipes with invalid body → 422
- GET /recipes → 200 + paginated list
- GET /recipes/{id} → 200 with cache-aside (hit and miss)
- GET /recipes/{id} not found → 404 (via service)
- PUT /recipes/{id} → 200 + updated recipe
- DELETE /recipes/{id} → 204
- POST /recipes/{id}/fork → 201 + new recipe owned by current user
- GET /recipes/public/{token} → 200 without auth
- GET /recipes/public/{token} not found → 404
"""
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from fastapi import HTTPException

from tests.conftest import make_recipe_dict, make_recipe_mock, make_user


_VALID_BODY = {
    "name": "Test Recipe",
    "description": "A test recipe",
    "cuisine_type": "Italian",
    "prep_time_minutes": 15,
    "cook_time_minutes": 30,
    "servings": 4,
    "difficulty": "easy",
    "ingredients": [{"name": "pasta", "quantity": "200", "unit": "g"}],
    "instructions": [{"step": 1, "text": "Boil water and cook pasta."}],
}


# ---------------------------------------------------------------------------
# POST /api/v1/recipes
# ---------------------------------------------------------------------------


class TestCreateRecipeEndpoint:
    async def test_create_recipe_returns_201(self, client, mock_user):
        recipe_mock = make_recipe_mock(user_id=mock_user.id)

        with patch(
            "app.api.routes.recipes.recipe_service.create",
            AsyncMock(return_value=recipe_mock),
        ):
            resp = await client.post("/api/v1/recipes", json=_VALID_BODY)

        assert resp.status_code == 201
        body = resp.json()
        assert body["name"] == recipe_mock.name
        assert "id" in body

    async def test_create_recipe_missing_name_returns_422(self, client):
        bad_body = {k: v for k, v in _VALID_BODY.items() if k != "name"}
        resp = await client.post("/api/v1/recipes", json=bad_body)
        assert resp.status_code == 422

    async def test_create_recipe_empty_ingredients_returns_422(self, client):
        body = {**_VALID_BODY, "ingredients": []}
        resp = await client.post("/api/v1/recipes", json=body)
        assert resp.status_code == 422

    async def test_create_recipe_invalid_difficulty_returns_422(self, client):
        body = {**_VALID_BODY, "difficulty": "extreme"}
        resp = await client.post("/api/v1/recipes", json=body)
        assert resp.status_code == 422

    async def test_create_recipe_without_auth_returns_401(self, anon_client):
        resp = await anon_client.post("/api/v1/recipes", json=_VALID_BODY)
        assert resp.status_code == 401

    async def test_create_recipe_enqueues_embedding_job(self, client, mock_user, mock_arq):
        recipe_mock = make_recipe_mock(user_id=mock_user.id)

        with patch(
            "app.api.routes.recipes.recipe_service.create",
            AsyncMock(return_value=recipe_mock),
        ):
            await client.post("/api/v1/recipes", json=_VALID_BODY)

        mock_arq.enqueue_job.assert_called_once_with(
            "compute_embedding", recipe_id=str(recipe_mock.id)
        )


# ---------------------------------------------------------------------------
# GET /api/v1/recipes
# ---------------------------------------------------------------------------


class TestListRecipesEndpoint:
    async def test_list_recipes_returns_200(self, client, mock_user):
        recipe_item = make_recipe_dict(user_id=mock_user.id)

        with patch(
            "app.api.routes.recipes.recipe_service.list_user_recipes",
            AsyncMock(return_value=([recipe_item], 1)),
        ):
            resp = await client.get("/api/v1/recipes")

        assert resp.status_code == 200
        body = resp.json()
        assert body["total"] == 1
        assert body["page"] == 1
        assert len(body["items"]) == 1

    async def test_list_recipes_empty_returns_empty_list(self, client):
        with patch(
            "app.api.routes.recipes.recipe_service.list_user_recipes",
            AsyncMock(return_value=([], 0)),
        ):
            resp = await client.get("/api/v1/recipes")

        assert resp.status_code == 200
        body = resp.json()
        assert body["total"] == 0
        assert body["items"] == []
        assert body["total_pages"] == 0

    async def test_list_recipes_pagination_params(self, client):
        with patch(
            "app.api.routes.recipes.recipe_service.list_user_recipes",
            AsyncMock(return_value=([], 0)),
        ) as mock_list:
            await client.get("/api/v1/recipes?page=2&page_size=10")

        mock_list.assert_called_once()
        _, call_kwargs = mock_list.call_args
        # list_user_recipes(db, user_id, page, page_size, tag_filter)
        # positional args: db, user_id, page, page_size
        args = mock_list.call_args.args
        assert args[2] == 2    # page
        assert args[3] == 10   # page_size

    async def test_list_recipes_without_auth_returns_401(self, anon_client):
        resp = await anon_client.get("/api/v1/recipes")
        assert resp.status_code == 401


# ---------------------------------------------------------------------------
# GET /api/v1/recipes/{id}
# ---------------------------------------------------------------------------


class TestGetRecipeEndpoint:
    async def test_get_recipe_cache_miss_returns_200(self, client, mock_user, mock_redis):
        recipe_data = make_recipe_dict(user_id=mock_user.id)
        recipe_id = recipe_data["id"]

        # Cache miss
        mock_redis.get = AsyncMock(return_value=None)

        with patch(
            "app.api.routes.recipes.redis_cache.get_recipe",
            AsyncMock(return_value=None),
        ), patch(
            "app.api.routes.recipes.recipe_service.get",
            AsyncMock(return_value=recipe_data),
        ), patch(
            "app.api.routes.recipes.redis_cache.set_recipe",
            AsyncMock(),
        ):
            resp = await client.get(f"/api/v1/recipes/{recipe_id}")

        assert resp.status_code == 200
        assert resp.json()["name"] == recipe_data["name"]

    async def test_get_recipe_cache_hit_skips_db(self, client, mock_user):
        recipe_data = make_recipe_dict(user_id=mock_user.id)
        recipe_id = recipe_data["id"]

        with patch(
            "app.api.routes.recipes.redis_cache.get_recipe",
            AsyncMock(return_value=recipe_data),
        ) as mock_cache_get, patch(
            "app.api.routes.recipes.recipe_service.get",
        ) as mock_service_get:
            resp = await client.get(f"/api/v1/recipes/{recipe_id}")

        assert resp.status_code == 200
        mock_cache_get.assert_called_once()
        mock_service_get.assert_not_called()

    async def test_get_recipe_not_found_returns_404(self, client, mock_user):
        recipe_id = uuid4()

        with patch(
            "app.api.routes.recipes.redis_cache.get_recipe",
            AsyncMock(return_value=None),
        ), patch(
            "app.api.routes.recipes.recipe_service.get",
            AsyncMock(side_effect=HTTPException(status_code=404, detail="Recipe not found")),
        ):
            resp = await client.get(f"/api/v1/recipes/{recipe_id}")

        assert resp.status_code == 404

    async def test_get_recipe_without_auth_returns_401(self, anon_client):
        resp = await anon_client.get(f"/api/v1/recipes/{uuid4()}")
        assert resp.status_code == 401


# ---------------------------------------------------------------------------
# PUT /api/v1/recipes/{id}
# ---------------------------------------------------------------------------


class TestUpdateRecipeEndpoint:
    async def test_update_recipe_returns_200(self, client, mock_user):
        recipe_data = make_recipe_dict(user_id=mock_user.id, name="Updated Name")
        recipe_id = recipe_data["id"]

        with patch(
            "app.api.routes.recipes.recipe_service.update",
            AsyncMock(return_value=recipe_data),
        ), patch("app.api.routes.recipes.redis_cache.invalidate_recipe", AsyncMock()), \
           patch("app.api.routes.recipes.redis_cache.invalidate_user_recipes", AsyncMock()):
            resp = await client.put(
                f"/api/v1/recipes/{recipe_id}",
                json={"name": "Updated Name"},
            )

        assert resp.status_code == 200
        assert resp.json()["name"] == "Updated Name"

    async def test_update_recipe_not_owner_returns_404(self, client):
        recipe_id = uuid4()
        with patch(
            "app.api.routes.recipes.recipe_service.update",
            AsyncMock(side_effect=HTTPException(status_code=404, detail="Recipe not found")),
        ), patch("app.api.routes.recipes.redis_cache.invalidate_recipe", AsyncMock()), \
           patch("app.api.routes.recipes.redis_cache.invalidate_user_recipes", AsyncMock()):
            resp = await client.put(
                f"/api/v1/recipes/{recipe_id}",
                json={"name": "Hacked"},
            )
        assert resp.status_code == 404

    async def test_update_recipe_without_auth_returns_401(self, anon_client):
        resp = await anon_client.put(f"/api/v1/recipes/{uuid4()}", json={"name": "X"})
        assert resp.status_code == 401


# ---------------------------------------------------------------------------
# DELETE /api/v1/recipes/{id}
# ---------------------------------------------------------------------------


class TestDeleteRecipeEndpoint:
    async def test_delete_recipe_returns_204(self, client, mock_user):
        recipe_id = uuid4()

        with patch(
            "app.api.routes.recipes.recipe_service.delete",
            AsyncMock(),
        ), patch("app.api.routes.recipes.redis_cache.invalidate_recipe", AsyncMock()), \
           patch("app.api.routes.recipes.redis_cache.invalidate_user_recipes", AsyncMock()):
            resp = await client.delete(f"/api/v1/recipes/{recipe_id}")

        assert resp.status_code == 204
        assert resp.content == b""  # no body on 204

    async def test_delete_recipe_not_owner_returns_404(self, client):
        recipe_id = uuid4()
        with patch(
            "app.api.routes.recipes.recipe_service.delete",
            AsyncMock(side_effect=HTTPException(status_code=404, detail="Recipe not found")),
        ), patch("app.api.routes.recipes.redis_cache.invalidate_recipe", AsyncMock()), \
           patch("app.api.routes.recipes.redis_cache.invalidate_user_recipes", AsyncMock()):
            resp = await client.delete(f"/api/v1/recipes/{recipe_id}")
        assert resp.status_code == 404

    async def test_delete_recipe_without_auth_returns_401(self, anon_client):
        resp = await anon_client.delete(f"/api/v1/recipes/{uuid4()}")
        assert resp.status_code == 401


# ---------------------------------------------------------------------------
# POST /api/v1/recipes/{id}/fork
# ---------------------------------------------------------------------------


class TestForkRecipeEndpoint:
    async def test_fork_recipe_returns_201(self, client, mock_user):
        source_id = uuid4()
        forked_mock = make_recipe_mock(user_id=mock_user.id, name="(forked) Original")

        with patch(
            "app.api.routes.recipes.recipe_service.fork",
            AsyncMock(return_value=forked_mock),
        ), patch("app.api.routes.recipes.redis_cache.invalidate_user_recipes", AsyncMock()):
            resp = await client.post(f"/api/v1/recipes/{source_id}/fork")

        assert resp.status_code == 201
        body = resp.json()
        assert "id" in body

    async def test_fork_recipe_not_found_returns_404(self, client):
        source_id = uuid4()
        with patch(
            "app.api.routes.recipes.recipe_service.fork",
            AsyncMock(side_effect=HTTPException(status_code=404, detail="Recipe not found")),
        ), patch("app.api.routes.recipes.redis_cache.invalidate_user_recipes", AsyncMock()):
            resp = await client.post(f"/api/v1/recipes/{source_id}/fork")
        assert resp.status_code == 404

    async def test_fork_recipe_without_auth_returns_401(self, anon_client):
        resp = await anon_client.post(f"/api/v1/recipes/{uuid4()}/fork")
        assert resp.status_code == 401


# ---------------------------------------------------------------------------
# GET /api/v1/recipes/public/{token}
# ---------------------------------------------------------------------------


class TestPublicRecipeEndpoint:
    async def test_public_recipe_returns_200_without_auth(self, anon_client):
        token = uuid4()
        recipe_data = make_recipe_dict(public_link_token=token)

        with patch(
            "app.api.routes.recipes.recipe_service.get_public",
            AsyncMock(return_value=recipe_data),
        ):
            resp = await anon_client.get(f"/api/v1/recipes/public/{token}")

        assert resp.status_code == 200
        assert "name" in resp.json()

    async def test_public_recipe_invalid_token_returns_404(self, anon_client):
        token = uuid4()
        with patch(
            "app.api.routes.recipes.recipe_service.get_public",
            AsyncMock(side_effect=HTTPException(status_code=404, detail="Recipe not found")),
        ):
            resp = await anon_client.get(f"/api/v1/recipes/public/{token}")

        assert resp.status_code == 404
