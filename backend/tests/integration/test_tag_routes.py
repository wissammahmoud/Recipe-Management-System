"""Integration tests for tag toggle/remove routes.

Verifies the critical bug fix: Redis recipe cache is invalidated after every
tag mutation so that subsequent GET /recipes/{id} returns fresh tag state.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient

from tests.conftest import make_recipe_mock

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_TAG_VALUES = ["favorite", "to_try", "made_before"]


@pytest.fixture()
def recipe_id():
    return uuid4()


@pytest.fixture()
def mock_user():
    u = MagicMock()
    u.id = uuid4()
    u.email = "test@example.com"
    return u


@pytest.fixture()
def mock_db():
    db = MagicMock()
    db.execute = AsyncMock()
    db.commit = AsyncMock()
    db.delete = AsyncMock()
    db.add = MagicMock()
    db.refresh = AsyncMock()
    return db


@pytest.fixture()
def mock_redis():
    r = MagicMock()
    r.get = AsyncMock(return_value=None)
    r.setex = AsyncMock()
    r.delete = AsyncMock()
    return r


@pytest.fixture()
async def client(mock_db, mock_user, mock_redis):
    from app.main import app
    from app.api.deps import get_current_user, get_db, get_redis

    async def _null_lifespan(_app):
        yield

    app.router.lifespan_context = _null_lifespan
    app.dependency_overrides[get_db] = lambda: mock_db
    app.dependency_overrides[get_current_user] = lambda: mock_user
    app.dependency_overrides[get_redis] = lambda: mock_redis

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as c:
        yield c

    app.dependency_overrides.clear()


# ---------------------------------------------------------------------------
# POST /api/v1/recipes/{id}/tags  (toggle)
# ---------------------------------------------------------------------------


class TestToggleTag:
    @pytest.mark.parametrize("tag", _TAG_VALUES)
    async def test_add_tag_returns_200(self, client, recipe_id, mock_user, tag):
        recipe_mock = make_recipe_mock(user_id=mock_user.id, id=recipe_id)
        with (
            patch(
                "app.services.tag_service.toggle_tag",
                AsyncMock(return_value=True),
            ),
            patch(
                "app.services.tag_service.get_tags",
                AsyncMock(return_value=[tag]),
            ),
            patch(
                "app.services.recipe_service._require_access",
                AsyncMock(return_value=(recipe_mock, "edit")),
            ),
        ):
            resp = await client.post(
                f"/api/v1/recipes/{recipe_id}/tags", json={"tag": tag}
            )
        assert resp.status_code == 200
        body = resp.json()
        assert body["toggled"] == tag
        assert body["added"] is True
        assert tag in body["tags"]

    async def test_invalid_tag_returns_400(self, client, recipe_id, mock_user):
        recipe_mock = make_recipe_mock(user_id=mock_user.id, id=recipe_id)
        with patch(
            "app.services.recipe_service._require_access",
            AsyncMock(return_value=(recipe_mock, "edit")),
        ):
            resp = await client.post(
                f"/api/v1/recipes/{recipe_id}/tags", json={"tag": "not_a_tag"}
            )
        assert resp.status_code == 422  # Pydantic rejects at schema level

    async def test_toggle_tag_invalidates_redis_cache(
        self, client, recipe_id, mock_user, mock_redis
    ):
        """Critical: Redis cache must be busted after every tag mutation."""
        recipe_mock = make_recipe_mock(user_id=mock_user.id, id=recipe_id)
        with (
            patch(
                "app.services.tag_service.toggle_tag",
                AsyncMock(return_value=True),
            ),
            patch(
                "app.services.tag_service.get_tags",
                AsyncMock(return_value=["favorite"]),
            ),
            patch(
                "app.services.recipe_service._require_access",
                AsyncMock(return_value=(recipe_mock, "edit")),
            ),
        ):
            resp = await client.post(
                f"/api/v1/recipes/{recipe_id}/tags", json={"tag": "favorite"}
            )
        assert resp.status_code == 200
        # Redis.delete must have been called with the recipe cache key
        mock_redis.delete.assert_called_once_with(f"recipe:{recipe_id}")

    async def test_remove_via_toggle_invalidates_cache(
        self, client, recipe_id, mock_user, mock_redis
    ):
        """Toggle that removes a tag must also bust the cache."""
        recipe_mock = make_recipe_mock(user_id=mock_user.id, id=recipe_id)
        with (
            patch(
                "app.services.tag_service.toggle_tag",
                AsyncMock(return_value=False),  # False = tag was removed
            ),
            patch(
                "app.services.tag_service.get_tags",
                AsyncMock(return_value=[]),
            ),
            patch(
                "app.services.recipe_service._require_access",
                AsyncMock(return_value=(recipe_mock, "edit")),
            ),
        ):
            resp = await client.post(
                f"/api/v1/recipes/{recipe_id}/tags", json={"tag": "favorite"}
            )
        assert resp.status_code == 200
        assert resp.json()["added"] is False
        mock_redis.delete.assert_called_once_with(f"recipe:{recipe_id}")


# ---------------------------------------------------------------------------
# DELETE /api/v1/recipes/{id}/tags/{tag}
# ---------------------------------------------------------------------------


class TestRemoveTag:
    async def test_remove_existing_tag_returns_204(
        self, client, recipe_id, mock_user
    ):
        recipe_mock = make_recipe_mock(user_id=mock_user.id, id=recipe_id)
        with (
            patch(
                "app.services.tag_service.remove_tag",
                AsyncMock(return_value=None),
            ),
            patch(
                "app.services.recipe_service._require_access",
                AsyncMock(return_value=(recipe_mock, "edit")),
            ),
        ):
            resp = await client.delete(
                f"/api/v1/recipes/{recipe_id}/tags/favorite"
            )
        assert resp.status_code == 204

    async def test_remove_nonexistent_tag_returns_404(
        self, client, recipe_id, mock_user
    ):
        from fastapi import HTTPException

        recipe_mock = make_recipe_mock(user_id=mock_user.id, id=recipe_id)
        with (
            patch(
                "app.services.tag_service.remove_tag",
                AsyncMock(
                    side_effect=HTTPException(status_code=404, detail="Tag not found")
                ),
            ),
            patch(
                "app.services.recipe_service._require_access",
                AsyncMock(return_value=(recipe_mock, "edit")),
            ),
        ):
            resp = await client.delete(
                f"/api/v1/recipes/{recipe_id}/tags/favorite"
            )
        assert resp.status_code == 404
        assert resp.json()["detail"] == "Tag not found"

    async def test_remove_tag_invalidates_redis_cache(
        self, client, recipe_id, mock_user, mock_redis
    ):
        """Critical: Redis cache must be busted after tag removal."""
        recipe_mock = make_recipe_mock(user_id=mock_user.id, id=recipe_id)
        with (
            patch(
                "app.services.tag_service.remove_tag",
                AsyncMock(return_value=None),
            ),
            patch(
                "app.services.recipe_service._require_access",
                AsyncMock(return_value=(recipe_mock, "edit")),
            ),
        ):
            resp = await client.delete(
                f"/api/v1/recipes/{recipe_id}/tags/to_try"
            )
        assert resp.status_code == 204
        # Redis.delete must have been called with the recipe cache key
        mock_redis.delete.assert_called_once_with(f"recipe:{recipe_id}")

    async def test_remove_requires_auth(self, client, recipe_id):
        """No auth → 401 (get_current_user raises)."""
        from app.main import app
        from app.api.deps import get_current_user
        from fastapi import HTTPException

        app.dependency_overrides[get_current_user] = lambda: (_ for _ in ()).throw(
            HTTPException(status_code=401, detail="Not authenticated")
        )
        resp = await client.delete(f"/api/v1/recipes/{recipe_id}/tags/favorite")
        assert resp.status_code == 401
