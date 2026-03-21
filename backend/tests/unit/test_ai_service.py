"""Unit tests for AI service.

All LLM calls are mocked — we test the service logic, not the LLM provider.

Business requirements covered:
- generate_recipe returns a structured dict from LLM JSON response
- recipe_qa is grounded in the recipe context (correct prompt construction)
- image_to_recipe raises ValueError for OpenAI provider (no vision support)
- _format_recipe_for_context serializes recipe fields into a readable string
- AI service tracks Prometheus metrics on success and failure
"""
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest

from app.services import ai_service
from app.services.ai_service import _format_recipe_for_context


# ---------------------------------------------------------------------------
# _format_recipe_for_context
# ---------------------------------------------------------------------------


class TestFormatRecipeForContext:
    def _make_recipe(self, **overrides):
        r = SimpleNamespace(
            name=overrides.get("name", "Pasta Carbonara"),
            cuisine_type=overrides.get("cuisine_type", "Italian"),
            prep_time_minutes=overrides.get("prep_time_minutes", 10),
            cook_time_minutes=overrides.get("cook_time_minutes", 20),
            servings=overrides.get("servings", 2),
            difficulty=overrides.get("difficulty", "easy"),
            ingredients=overrides.get(
                "ingredients",
                [{"name": "pasta", "quantity": "200", "unit": "g"}],
            ),
            instructions=overrides.get(
                "instructions",
                [{"step": 1, "text": "Boil water and cook pasta."}],
            ),
        )
        return r

    def test_output_contains_recipe_name(self):
        recipe = self._make_recipe(name="Test Dish")
        context = _format_recipe_for_context(recipe)
        assert "Test Dish" in context

    def test_output_contains_cuisine_type(self):
        recipe = self._make_recipe(cuisine_type="Japanese")
        context = _format_recipe_for_context(recipe)
        assert "Japanese" in context

    def test_output_contains_ingredient_names(self):
        recipe = self._make_recipe(
            ingredients=[{"name": "garlic", "quantity": "3", "unit": "cloves"}]
        )
        context = _format_recipe_for_context(recipe)
        assert "garlic" in context

    def test_output_contains_instruction_text(self):
        recipe = self._make_recipe(
            instructions=[{"step": 1, "text": "Mince the garlic finely."}]
        )
        context = _format_recipe_for_context(recipe)
        assert "Mince the garlic finely." in context

    def test_empty_ingredients_does_not_crash(self):
        recipe = self._make_recipe(ingredients=[])
        context = _format_recipe_for_context(recipe)
        assert "Ingredients:" in context

    def test_empty_instructions_does_not_crash(self):
        recipe = self._make_recipe(instructions=[])
        context = _format_recipe_for_context(recipe)
        assert "Instructions:" in context


# ---------------------------------------------------------------------------
# generate_recipe()
# ---------------------------------------------------------------------------


def _mock_llm_response(content_dict: dict):
    """Build a minimal mock that mimics openai ChatCompletion response."""
    msg = MagicMock()
    msg.content = json.dumps(content_dict)
    choice = MagicMock()
    choice.message = msg
    response = MagicMock()
    response.choices = [choice]
    return response


class TestGenerateRecipe:
    async def test_returns_parsed_dict_from_llm(self):
        expected = {
            "name": "Lemon Garlic Chicken",
            "cuisine_type": "American",
            "prep_time_minutes": 15,
            "cook_time_minutes": 25,
            "servings": 4,
            "difficulty": "easy",
            "ingredients": [{"name": "chicken", "quantity": "500", "unit": "g"}],
            "instructions": [{"step": 1, "text": "Season chicken"}],
        }

        with patch.object(
            ai_service.client.chat.completions,
            "create",
            new_callable=AsyncMock,
            return_value=_mock_llm_response(expected),
        ):
            result = await ai_service.generate_recipe("lemon garlic chicken")

        assert result["name"] == "Lemon Garlic Chicken"
        assert result["difficulty"] == "easy"
        assert isinstance(result["ingredients"], list)

    async def test_increments_prometheus_duration_metric(self):
        expected = {"name": "Test", "ingredients": [], "instructions": []}

        with patch.object(
            ai_service.client.chat.completions,
            "create",
            new_callable=AsyncMock,
            return_value=_mock_llm_response(expected),
        ):
            with patch.object(ai_service.ai_api_call_duration, "labels") as mock_labels:
                mock_obs = MagicMock()
                mock_labels.return_value = mock_obs

                await ai_service.generate_recipe("test prompt")

        mock_labels.assert_called_once()
        mock_obs.observe.assert_called_once()


# ---------------------------------------------------------------------------
# recipe_qa()
# ---------------------------------------------------------------------------


class TestRecipeQA:
    async def test_qa_includes_recipe_context_in_llm_call(self):
        """The LLM call must include the recipe context so the answer is grounded."""
        import types

        recipe = types.SimpleNamespace(
            name="Risotto",
            cuisine_type="Italian",
            prep_time_minutes=10,
            cook_time_minutes=30,
            servings=2,
            difficulty="medium",
            ingredients=[{"name": "arborio rice", "quantity": "200", "unit": "g"}],
            instructions=[{"step": 1, "text": "Sauté onions"}],
        )

        qa_json = json.dumps({
            "answer": "You need arborio rice for risotto.",
            "action": None,
            "updates": None,
        })

        with patch.object(
            ai_service.client.chat.completions,
            "create",
            new_callable=AsyncMock,
        ) as mock_create:
            msg = MagicMock()
            msg.content = qa_json
            choice = MagicMock()
            choice.message = msg
            mock_create.return_value = MagicMock(choices=[choice])

            result = await ai_service.recipe_qa(recipe, "What rice do I need?")

        assert result["answer"] == "You need arborio rice for risotto."
        # Verify the call included recipe context
        call_kwargs = mock_create.call_args.kwargs
        user_msg = next(m for m in call_kwargs["messages"] if m["role"] == "user")
        assert "Risotto" in user_msg["content"]
        assert "What rice do I need?" in user_msg["content"]

    async def test_qa_system_prompt_instructs_modification(self):
        """System prompt must instruct the LLM about recipe modifications."""
        import types

        recipe = types.SimpleNamespace(
            name="Test", cuisine_type="X", prep_time_minutes=1,
            cook_time_minutes=1, servings=1, difficulty="easy",
            ingredients=[], instructions=[],
        )

        qa_json = json.dumps({
            "answer": "Answer here",
            "action": None,
            "updates": None,
        })

        with patch.object(
            ai_service.client.chat.completions,
            "create",
            new_callable=AsyncMock,
        ) as mock_create:
            msg = MagicMock()
            msg.content = qa_json
            mock_create.return_value = MagicMock(choices=[MagicMock(message=msg)])

            await ai_service.recipe_qa(recipe, "Test question?")

        system_msg = mock_create.call_args.kwargs["messages"][0]
        assert system_msg["role"] == "system"
        # The prompt should instruct about modifications (scale, substitute, etc.)
        assert "update_recipe" in system_msg["content"]


# ---------------------------------------------------------------------------
# image_to_recipe()
# ---------------------------------------------------------------------------


class TestImageToRecipe:
    async def test_raises_value_error_for_openai_provider(self):
        """GPT-4o-mini has no vision — must raise before calling the API."""
        with patch.object(ai_service.settings, "AI_PROVIDER", "openai"):
            with pytest.raises(ValueError, match="does not support vision"):
                await ai_service.image_to_recipe(b"fake_image_bytes", "image/jpeg")

    async def test_returns_parsed_dict_for_valid_provider(self):
        expected = {
            "name": "Pancakes",
            "cuisine_type": "American",
            "difficulty": "easy",
            "ingredients": [],
            "instructions": [],
        }

        with patch.object(ai_service.settings, "AI_PROVIDER", "openrouter"):
            with patch.object(
                ai_service.client.chat.completions,
                "create",
                new_callable=AsyncMock,
                return_value=_mock_llm_response(expected),
            ):
                result = await ai_service.image_to_recipe(b"fake_image", "image/jpeg")

        assert result["name"] == "Pancakes"

    async def test_image_is_base64_encoded_in_llm_call(self):
        import base64

        image_bytes = b"fake_image_data_here"

        with patch.object(ai_service.settings, "AI_PROVIDER", "openrouter"):
            with patch.object(
                ai_service.client.chat.completions,
                "create",
                new_callable=AsyncMock,
                return_value=_mock_llm_response({"name": "Test", "ingredients": [], "instructions": []}),
            ) as mock_create:
                await ai_service.image_to_recipe(image_bytes, "image/jpeg")

        call_kwargs = mock_create.call_args.kwargs
        user_content = call_kwargs["messages"][0]["content"]
        image_part = next(p for p in user_content if p["type"] == "image_url")
        expected_b64 = base64.b64encode(image_bytes).decode()
        assert expected_b64 in image_part["image_url"]["url"]
