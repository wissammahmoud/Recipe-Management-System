"""Unit tests for URL import service.

Tests the pure utility functions that have no external dependencies.
The SSRF validation and social URL detection are security-critical.

Business requirements covered:
- SSRF: only HTTPS URLs allowed; private IPs and localhost blocked immediately
- Social URLs (Instagram, TikTok) are routed to the Supadata API path
- Schema.org JSON-LD is parsed without LLM calls (zero token fast path)
- ISO 8601 durations (PT30M, PT1H30M) are converted to minutes
- Image URLs are extracted correctly from string/list/object schema.org fields
"""
import pytest
from fastapi import HTTPException

from app.services.url_import_service import (
    _is_social_url,
    _parse_iso_duration,
    _extract_image_url,
    _parse_schema_recipe,
)
from app.api.routes.ai import _validate_import_url


# ---------------------------------------------------------------------------
# _validate_import_url — SSRF prevention
# ---------------------------------------------------------------------------


class TestValidateImportUrl:
    def test_rejects_http_url(self):
        with pytest.raises(HTTPException) as exc:
            _validate_import_url("http://example.com/recipe")
        assert exc.value.status_code == 400
        assert "HTTPS" in exc.value.detail

    def test_rejects_localhost_by_hostname(self):
        # hostname form — note: DNS-resolved later, but common localhost variants:
        # Pure IP localhost is caught, hostname localhost passes DNS check at runtime.
        # The loopback IP 127.0.0.1 must be blocked.
        with pytest.raises(HTTPException):
            _validate_import_url("https://127.0.0.1/recipe")

    def test_rejects_private_ipv4(self):
        with pytest.raises(HTTPException):
            _validate_import_url("https://192.168.1.100/recipe")

    def test_rejects_private_ipv4_10_block(self):
        with pytest.raises(HTTPException):
            _validate_import_url("https://10.0.0.1/recipe")

    def test_rejects_link_local_169_address(self):
        with pytest.raises(HTTPException):
            _validate_import_url("https://169.254.169.254/latest/meta-data/")

    def test_accepts_valid_https_url(self):
        # Should not raise
        _validate_import_url("https://www.allrecipes.com/recipe/12345/pasta/")

    def test_accepts_instagram_url_not_blocked(self):
        """Instagram is routed via Supadata API (not direct fetch) — must not be SSRF-blocked."""
        _validate_import_url("https://www.instagram.com/p/ABC123/")

    def test_accepts_tiktok_url_not_blocked(self):
        _validate_import_url("https://www.tiktok.com/@chef/video/123456")


# ---------------------------------------------------------------------------
# _is_social_url
# ---------------------------------------------------------------------------


class TestIsSocialUrl:
    def test_instagram_com_is_social(self):
        assert _is_social_url("https://www.instagram.com/p/ABC/") is True

    def test_instagram_without_www_is_social(self):
        assert _is_social_url("https://instagram.com/p/ABC/") is True

    def test_tiktok_com_is_social(self):
        assert _is_social_url("https://www.tiktok.com/@user/video/123") is True

    def test_regular_website_is_not_social(self):
        assert _is_social_url("https://www.allrecipes.com/recipe/123/") is False

    def test_youtube_is_not_social(self):
        assert _is_social_url("https://www.youtube.com/watch?v=abc") is False

    def test_empty_url_is_not_social(self):
        assert _is_social_url("") is False


# ---------------------------------------------------------------------------
# _parse_iso_duration
# ---------------------------------------------------------------------------


class TestParseIsoDuration:
    def test_pt30m_parses_to_30(self):
        assert _parse_iso_duration("PT30M") == 30

    def test_pt1h_parses_to_60(self):
        assert _parse_iso_duration("PT1H") == 60

    def test_pt1h30m_parses_to_90(self):
        assert _parse_iso_duration("PT1H30M") == 90

    def test_pt2h15m_parses_to_135(self):
        assert _parse_iso_duration("PT2H15M") == 135

    def test_none_returns_none(self):
        assert _parse_iso_duration(None) is None

    def test_empty_string_returns_none(self):
        assert _parse_iso_duration("") is None

    def test_invalid_format_returns_none(self):
        assert _parse_iso_duration("30 minutes") is None

    def test_pt0m_returns_none(self):
        """Zero duration should return None (not a useful value)."""
        assert _parse_iso_duration("PT0M") is None


# ---------------------------------------------------------------------------
# _extract_image_url
# ---------------------------------------------------------------------------


class TestExtractImageUrl:
    def test_string_image_returns_string(self):
        assert _extract_image_url("https://example.com/img.jpg") == "https://example.com/img.jpg"

    def test_list_of_strings_returns_first(self):
        assert _extract_image_url(["https://a.com/1.jpg", "https://b.com/2.jpg"]) == "https://a.com/1.jpg"

    def test_dict_with_url_key_returns_url(self):
        assert _extract_image_url({"url": "https://example.com/img.jpg"}) == "https://example.com/img.jpg"

    def test_none_returns_none(self):
        assert _extract_image_url(None) is None

    def test_empty_list_returns_none(self):
        assert _extract_image_url([]) is None


# ---------------------------------------------------------------------------
# _parse_schema_recipe — schema.org/Recipe JSON-LD parsing
# ---------------------------------------------------------------------------


class TestParseSchemaRecipe:
    def _minimal_schema(self, **overrides) -> dict:
        base = {
            "@type": "Recipe",
            "name": "Spaghetti Bolognese",
            "description": "Classic Italian pasta",
            "recipeCuisine": "Italian",
            "prepTime": "PT15M",
            "cookTime": "PT30M",
            "recipeYield": "4 servings",
            "recipeIngredient": ["500g spaghetti", "300g beef mince"],
            "recipeInstructions": [
                {"@type": "HowToStep", "text": "Boil water"},
                {"@type": "HowToStep", "text": "Brown the beef"},
            ],
            "image": "https://example.com/pasta.jpg",
        }
        base.update(overrides)
        return base

    def test_name_is_extracted(self):
        result = _parse_schema_recipe(self._minimal_schema())
        assert result["name"] == "Spaghetti Bolognese"

    def test_prep_time_is_parsed_to_minutes(self):
        result = _parse_schema_recipe(self._minimal_schema(prepTime="PT15M"))
        assert result["prep_time_minutes"] == 15

    def test_cook_time_is_parsed_to_minutes(self):
        result = _parse_schema_recipe(self._minimal_schema(cookTime="PT30M"))
        assert result["cook_time_minutes"] == 30

    def test_servings_parsed_from_yield_string(self):
        result = _parse_schema_recipe(self._minimal_schema(recipeYield="4 servings"))
        assert result["servings"] == 4

    def test_ingredients_become_list_of_dicts(self):
        result = _parse_schema_recipe(self._minimal_schema())
        assert isinstance(result["ingredients"], list)
        assert all("name" in i for i in result["ingredients"])

    def test_instructions_become_list_with_step_and_text(self):
        result = _parse_schema_recipe(self._minimal_schema())
        assert isinstance(result["instructions"], list)
        for step in result["instructions"]:
            assert "step" in step
            assert "text" in step

    def test_string_instructions_are_handled(self):
        result = _parse_schema_recipe(self._minimal_schema(
            recipeInstructions=["Boil water", "Add pasta"]
        ))
        assert result["instructions"][0]["text"] == "Boil water"

    def test_image_url_is_extracted(self):
        result = _parse_schema_recipe(self._minimal_schema(image="https://example.com/img.jpg"))
        assert result["image_url"] == "https://example.com/img.jpg"

    def test_missing_name_defaults_to_untitled(self):
        data = self._minimal_schema()
        del data["name"]
        result = _parse_schema_recipe(data)
        assert result["name"] == "Untitled Recipe"
