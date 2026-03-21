"""Unit tests for recipe service — focusing on Row-Level Security (RLS).

The RLS helpers _require_owner and _require_access are the security gatekeepers
for all recipe mutations and reads. A bug here means data leakage between users.

Business requirements covered:
- Users can only read/edit/delete their own recipes
- Users granted a share can read (view) or read+write (edit) shared recipes
- Soft-deleted recipes (deleted_at IS NOT NULL) are invisible to all users
- Forked recipes are owned by the forking user, not the original owner
- Fork description must attribute the original owner
"""
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from fastapi import HTTPException

from app.services import recipe_service
from app.services.recipe_service import _require_owner, _require_access


# ---------------------------------------------------------------------------
# _require_owner
# ---------------------------------------------------------------------------


class TestRequireOwner:
    def _db_returning(self, recipe):
        result = MagicMock()
        result.scalar_one_or_none.return_value = recipe
        db = AsyncMock()
        db.execute = AsyncMock(return_value=result)
        return db

    async def test_owner_gets_their_recipe(self):
        recipe = MagicMock()
        recipe.id = uuid4()
        db = self._db_returning(recipe)

        returned = await _require_owner(db, recipe.id, uuid4())

        assert returned is recipe

    async def test_non_owner_gets_404(self):
        """A different user_id finds nothing → _require_owner raises 404."""
        db = self._db_returning(None)  # DB returns nothing for wrong user

        with pytest.raises(HTTPException) as exc:
            await _require_owner(db, uuid4(), uuid4())

        assert exc.value.status_code == 404
        assert "Recipe not found" in exc.value.detail

    async def test_soft_deleted_recipe_gets_404(self):
        """Soft-deleted recipes are filtered in the WHERE clause — returns None."""
        db = self._db_returning(None)  # deleted_at filter excludes it

        with pytest.raises(HTTPException) as exc:
            await _require_owner(db, uuid4(), uuid4())

        assert exc.value.status_code == 404


# ---------------------------------------------------------------------------
# _require_access
# ---------------------------------------------------------------------------


class TestRequireAccess:
    def _db_returning(self, recipe, share_permission):
        """Mock DB returning a (Recipe, permission) row."""
        row = (recipe, share_permission) if recipe else None
        result = MagicMock()
        result.first.return_value = row
        db = AsyncMock()
        db.execute = AsyncMock(return_value=result)
        return db

    async def test_owner_gets_edit_permission(self):
        recipe = MagicMock()
        user_id = uuid4()
        recipe.user_id = user_id  # Same user → owner path
        db = self._db_returning(recipe, None)  # No share row

        returned_recipe, perm = await _require_access(db, recipe.id, user_id)

        assert returned_recipe is recipe
        assert perm == "edit"

    async def test_shared_view_user_gets_view_permission(self):
        recipe = MagicMock()
        recipe.user_id = uuid4()  # Different owner
        shared_user_id = uuid4()
        db = self._db_returning(recipe, "view")  # Share row with view

        _, perm = await _require_access(db, recipe.id, shared_user_id)

        assert perm == "view"

    async def test_shared_edit_user_gets_edit_permission(self):
        recipe = MagicMock()
        recipe.user_id = uuid4()
        shared_user_id = uuid4()
        db = self._db_returning(recipe, "edit")

        _, perm = await _require_access(db, recipe.id, shared_user_id)

        assert perm == "edit"

    async def test_no_access_raises_404(self):
        """Unrelated user has no row in the result → 404."""
        db = self._db_returning(None, None)

        with pytest.raises(HTTPException) as exc:
            await _require_access(db, uuid4(), uuid4())

        assert exc.value.status_code == 404

    async def test_require_edit_with_only_view_raises_403(self):
        """If require_edit=True but user only has view, reject with 403."""
        recipe = MagicMock()
        recipe.user_id = uuid4()
        shared_user_id = uuid4()
        db = self._db_returning(recipe, "view")

        with pytest.raises(HTTPException) as exc:
            await _require_access(db, recipe.id, shared_user_id, require_edit=True)

        assert exc.value.status_code == 403
        assert "Edit access required" in exc.value.detail

    async def test_require_edit_with_edit_permission_succeeds(self):
        recipe = MagicMock()
        recipe.user_id = uuid4()
        shared_user_id = uuid4()
        db = self._db_returning(recipe, "edit")

        returned_recipe, perm = await _require_access(
            db, recipe.id, shared_user_id, require_edit=True
        )

        assert perm == "edit"


# ---------------------------------------------------------------------------
# create()
# ---------------------------------------------------------------------------


class TestCreate:
    async def test_create_sets_embedding_status_to_pending(self):
        from app.schemas.recipe import RecipeCreate, IngredientItem, InstructionStep

        body = RecipeCreate(
            name="Pasta",
            description="Simple pasta",
            cuisine_type="Italian",
            prep_time_minutes=10,
            cook_time_minutes=20,
            servings=2,
            difficulty="easy",
            ingredients=[IngredientItem(name="pasta", quantity="200", unit="g")],
            instructions=[InstructionStep(step=1, text="Boil water")],
        )

        db = AsyncMock()
        db.add = MagicMock()
        db.commit = AsyncMock()
        db.refresh = AsyncMock()

        recipe = await recipe_service.create(db, uuid4(), body)

        db.add.assert_called_once()
        added = db.add.call_args[0][0]
        assert added.embedding_status == "pending"
        assert added.name == "Pasta"

    async def test_create_serializes_ingredients_to_dicts(self):
        from app.schemas.recipe import RecipeCreate, IngredientItem, InstructionStep

        body = RecipeCreate(
            name="Pasta",
            description="Simple",
            cuisine_type="Italian",
            prep_time_minutes=10,
            cook_time_minutes=20,
            servings=2,
            difficulty="easy",
            ingredients=[IngredientItem(name="garlic", quantity="3", unit="cloves")],
            instructions=[InstructionStep(step=1, text="Chop garlic")],
        )
        db = AsyncMock()
        db.add = MagicMock()
        db.commit = AsyncMock()
        db.refresh = AsyncMock()

        await recipe_service.create(db, uuid4(), body)

        added = db.add.call_args[0][0]
        assert isinstance(added.ingredients[0], dict)
        assert added.ingredients[0]["name"] == "garlic"


# ---------------------------------------------------------------------------
# delete() — soft delete
# ---------------------------------------------------------------------------


class TestDelete:
    async def test_delete_sets_deleted_at_not_hard_deletes(self):
        recipe = MagicMock()
        recipe.deleted_at = None

        with patch(
            "app.services.recipe_service._require_owner",
            AsyncMock(return_value=recipe),
        ):
            db = AsyncMock()
            db.commit = AsyncMock()

            await recipe_service.delete(db, uuid4(), uuid4())

        assert recipe.deleted_at is not None
        # Ensure it's a recent timestamp
        delta = datetime.now(timezone.utc) - recipe.deleted_at.replace(
            tzinfo=timezone.utc
        ) if recipe.deleted_at.tzinfo is None else datetime.now(timezone.utc) - recipe.deleted_at
        assert delta.total_seconds() < 5


# ---------------------------------------------------------------------------
# fork()
# ---------------------------------------------------------------------------


class TestFork:
    async def test_fork_creates_new_recipe_owned_by_forking_user(self):
        original_owner_id = uuid4()
        forking_user_id = uuid4()

        original = MagicMock()
        original.user_id = original_owner_id
        original.name = "Original Recipe"
        original.description = "The original"
        original.ingredients = [{"name": "eggs", "quantity": "2", "unit": ""}]
        original.instructions = [{"step": 1, "text": "Crack eggs"}]
        original.cuisine_type = "French"
        original.prep_time_minutes = 5
        original.cook_time_minutes = 10
        original.servings = 1
        original.difficulty = "easy"
        original.image_url = None
        original.is_ai_generated = False

        owner_name_result = MagicMock()
        owner_name_result.scalar_one_or_none.return_value = "Chef Alice"

        access_result = MagicMock()
        access_result.first.return_value = (original, "view")

        db = AsyncMock()
        db.execute = AsyncMock(side_effect=[access_result, owner_name_result])
        db.add = MagicMock()
        db.commit = AsyncMock()
        db.refresh = AsyncMock()

        await recipe_service.fork(db, original.id, forking_user_id)

        db.add.assert_called_once()
        forked = db.add.call_args[0][0]
        assert forked.user_id == forking_user_id

    async def test_fork_prepends_attribution_to_description(self):
        original_owner_id = uuid4()
        original = MagicMock()
        original.user_id = original_owner_id
        original.name = "Recipe"
        original.description = "Tasty dish"
        original.ingredients = []
        original.instructions = []
        original.cuisine_type = "Italian"
        original.prep_time_minutes = 10
        original.cook_time_minutes = 20
        original.servings = 2
        original.difficulty = "easy"
        original.image_url = None
        original.is_ai_generated = False

        owner_name_result = MagicMock()
        owner_name_result.scalar_one_or_none.return_value = "Chef Bob"

        access_result = MagicMock()
        access_result.first.return_value = (original, "view")

        db = AsyncMock()
        db.execute = AsyncMock(side_effect=[access_result, owner_name_result])
        db.add = MagicMock()
        db.commit = AsyncMock()
        db.refresh = AsyncMock()

        await recipe_service.fork(db, original.id, uuid4())

        forked = db.add.call_args[0][0]
        assert "(forked from @Chef Bob)" in forked.description

    async def test_fork_does_not_copy_public_link_token(self):
        """Forked recipe must not inherit the original's public link."""
        original = MagicMock()
        original.user_id = uuid4()
        original.name = "Public Recipe"
        original.description = ""
        original.ingredients = []
        original.instructions = []
        original.cuisine_type = "Italian"
        original.prep_time_minutes = 10
        original.cook_time_minutes = 20
        original.servings = 2
        original.difficulty = "easy"
        original.image_url = None
        original.is_ai_generated = False
        original.public_link_token = uuid4()  # Has a public link

        owner_name_result = MagicMock()
        owner_name_result.scalar_one_or_none.return_value = "Chef"

        access_result = MagicMock()
        access_result.first.return_value = (original, "view")

        db = AsyncMock()
        db.execute = AsyncMock(side_effect=[access_result, owner_name_result])
        db.add = MagicMock()
        db.commit = AsyncMock()
        db.refresh = AsyncMock()

        await recipe_service.fork(db, original.id, uuid4())

        forked = db.add.call_args[0][0]
        # Forked recipe should not have a public_link_token set
        assert not hasattr(forked, "public_link_token") or forked.public_link_token is None
