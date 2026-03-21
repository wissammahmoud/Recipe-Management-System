"""URL-to-recipe import service.

Handles both social media (Instagram/TikTok via Supadata API) and
regular recipe websites (Schema.org JSON-LD + LLM fallback).
"""

from __future__ import annotations

import json
import time
from typing import Any
from urllib.parse import urlparse

import httpx
import openai
import structlog
from bs4 import BeautifulSoup

from app.config import settings
from app.metrics import ai_api_call_duration, ai_api_errors
from app.services.ai_service import client, _extract_json, _handle_rate_limit

logger = structlog.get_logger()

_HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; RecipeBot/1.0)"
}

_SOCIAL_DOMAINS = {
    "instagram.com",
    "www.instagram.com",
    "tiktok.com",
    "www.tiktok.com",
}


def _is_social_url(url: str) -> bool:
    return (urlparse(url).hostname or "") in _SOCIAL_DOMAINS


# ---------------------------------------------------------------------------
# Main dispatcher
# ---------------------------------------------------------------------------


async def import_recipe_from_url(url: str) -> dict:
    """Dispatch to social or web extraction path based on URL domain."""
    if _is_social_url(url):
        return await _import_from_social(url)
    return await _import_from_web(url)


# ---------------------------------------------------------------------------
# Social media path (Supadata API)
# ---------------------------------------------------------------------------


async def _import_from_social(url: str) -> dict:
    """Fetch Instagram/TikTok post metadata via Supadata API."""
    if not settings.SUPADATA_API_KEY:
        raise ValueError("SUPADATA_API_KEY not configured")

    async with httpx.AsyncClient(timeout=10.0) as http:
        resp = await http.get(
            "https://api.supadata.ai/v1/metadata",
            headers={"x-api-key": settings.SUPADATA_API_KEY},
            params={"url": url},
        )
        resp.raise_for_status()
        data = resp.json()

    description = (data.get("description") or "").strip()
    if not description:
        raise ValueError("No recipe content found in this post.")

    author_name = (data.get("author") or {}).get("displayName", "")
    thumbnail_url = (data.get("media") or {}).get("thumbnailUrl")

    result = await _llm_extract_recipe(description, source_url=url)

    if thumbnail_url:
        result.setdefault("image_url", thumbnail_url)
    if author_name and not result.get("description"):
        result["description"] = f"Recipe by {author_name}."

    return result


# ---------------------------------------------------------------------------
# Web scraping path (BeautifulSoup + optional LLM)
# ---------------------------------------------------------------------------


async def _import_from_web(url: str) -> dict:
    """Fetch page, try JSON-LD first, fall back to LLM extraction."""
    async with httpx.AsyncClient(
        timeout=15.0, follow_redirects=True, headers=_HEADERS
    ) as http:
        resp = await http.get(url)
        resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "html.parser")

    # Fast path: structured data (zero LLM tokens)
    for tag in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(tag.string or "")
            items = data if isinstance(data, list) else [data]
            for item in items:
                if item.get("@type") == "Recipe":
                    recipe = _parse_schema_recipe(item)
                    recipe["source_url"] = url
                    return recipe
        except (json.JSONDecodeError, AttributeError):
            continue

    # Slow path: LLM extraction
    page_text = soup.get_text(separator="\n", strip=True)[:6000]
    return await _llm_extract_recipe(page_text, source_url=url)


def _parse_schema_recipe(data: dict) -> dict[str, Any]:
    """Map schema.org/Recipe fields to RecipeCreate schema."""
    ingredients_raw = data.get("recipeIngredient", [])
    ingredients = [
        {"name": ing, "quantity": "", "unit": ""}
        for ing in ingredients_raw
        if isinstance(ing, str)
    ]

    instructions_raw = data.get("recipeInstructions", [])
    instructions = []
    for idx, step in enumerate(instructions_raw):
        if isinstance(step, str):
            instructions.append({"step": idx + 1, "text": step})
        elif isinstance(step, dict):
            instructions.append({
                "step": idx + 1,
                "text": step.get("text", step.get("name", "")),
            })

    # Parse ISO 8601 duration (PT30M, PT1H30M)
    prep_time = _parse_iso_duration(data.get("prepTime"))
    cook_time = _parse_iso_duration(data.get("cookTime"))

    servings = None
    yield_val = data.get("recipeYield")
    if isinstance(yield_val, list):
        yield_val = yield_val[0] if yield_val else None
    if yield_val:
        try:
            servings = int("".join(c for c in str(yield_val) if c.isdigit()) or "0") or None
        except ValueError:
            pass

    return {
        "name": data.get("name", "Untitled Recipe"),
        "description": data.get("description", ""),
        "cuisine_type": data.get("recipeCuisine", None),
        "prep_time_minutes": prep_time,
        "cook_time_minutes": cook_time,
        "servings": servings,
        "difficulty": None,
        "ingredients": ingredients,
        "instructions": instructions,
        "image_url": _extract_image_url(data.get("image")),
    }


def _parse_iso_duration(duration: str | None) -> int | None:
    """Parse ISO 8601 duration like PT30M or PT1H30M to minutes."""
    if not duration or not isinstance(duration, str):
        return None
    import re

    match = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?", duration)
    if not match:
        return None
    hours = int(match.group(1) or 0)
    minutes = int(match.group(2) or 0)
    return hours * 60 + minutes or None


def _extract_image_url(image: Any) -> str | None:
    """Extract image URL from schema.org image field (string, list, or object)."""
    if isinstance(image, str):
        return image
    if isinstance(image, list) and image:
        return _extract_image_url(image[0])
    if isinstance(image, dict):
        return image.get("url")
    return None


# ---------------------------------------------------------------------------
# LLM extraction fallback
# ---------------------------------------------------------------------------


async def _llm_extract_recipe(text: str, source_url: str) -> dict:
    """Use LLM to extract recipe from raw text."""
    start = time.time()
    try:
        response = await client.chat.completions.create(
            model=settings.AI_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Extract the recipe from the provided text (webpage or social media caption). "
                        "Return valid JSON with keys: name, description, cuisine_type, "
                        "prep_time_minutes, cook_time_minutes, servings, difficulty "
                        "(easy|medium|hard), ingredients (list of {name, quantity, unit}), "
                        "instructions (list of {step, text}). "
                        'If no recipe is found, return {"error": "no_recipe_found"}.'
                    ),
                },
                {"role": "user", "content": text},
            ],
            max_tokens=3000,
            response_format={"type": "json_object"},
            timeout=float(settings.AI_REQUEST_TIMEOUT),
        )
        result = _extract_json(response.choices[0].message.content)
        result["source_url"] = source_url
        ai_api_call_duration.labels(
            provider=settings.AI_PROVIDER, model=settings.AI_MODEL
        ).observe(time.time() - start)
        return result
    except openai.RateLimitError as exc:
        ai_api_errors.labels(
            provider=settings.AI_PROVIDER, error_type="RateLimitError"
        ).inc()
        raise _handle_rate_limit(exc) from exc
    except Exception as exc:
        ai_api_errors.labels(
            provider=settings.AI_PROVIDER, error_type=type(exc).__name__
        ).inc()
        logger.error("llm_extract_recipe_failed", error=str(exc))
        raise
