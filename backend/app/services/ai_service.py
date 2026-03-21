"""AI service — recipe generation, parsing, Q&A, and image extraction.

Uses OpenAI-compatible SDK with provider switching via AI_PROVIDER.
All calls are traced by Opik via `track_openai` wrapper.
"""

from __future__ import annotations

import base64
import json
import re
import time
from typing import Any

import openai
import structlog
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from app.config import settings
from app.metrics import ai_api_call_duration, ai_api_errors


class AIRateLimitError(Exception):
    """Raised when the upstream AI provider returns HTTP 429.

    Attributes:
        retry_after:  Seconds to wait before retrying (parsed from the API
                      response, or a sensible default).
        user_message: A short, user-facing explanation.
    """

    def __init__(self, retry_after: float = 10.0, provider: str = "AI"):
        self.retry_after = retry_after
        self.user_message = (
            f"{provider} rate limit reached. Please try again in "
            f"{int(retry_after)} seconds."
        )
        super().__init__(self.user_message)


def _extract_json(content: str) -> dict:
    """Parse JSON from an LLM response, handling markdown fences, preamble,
    trailing commas, single quotes, and other common LLM quirks.

    Some models (Gemini 2.5 Flash, Qwen3) wrap output in ```json...``` blocks,
    prepend explanatory text, include <thinking>...</thinking> blocks, or produce
    JSON with trailing commas / single-quoted keys even when
    response_format=json_object is set.
    """
    # Strip Gemini/Qwen3 thinking blocks (must happen before fence stripping)
    content = re.sub(r"<thinking>.*?</thinking>", "", content, flags=re.DOTALL)
    content = re.sub(r"<think>.*?</think>", "", content, flags=re.DOTALL)
    # Strip markdown code fences: ```json ... ``` or ``` ... ```
    content = re.sub(r"```(?:json)?\s*", "", content)
    content = re.sub(r"```", "", content)
    # Seek to the first JSON object/array boundary ( { or [ )
    match = re.search(r"[\[{]", content)
    if match:
        content = content[match.start():]
    content = content.strip()

    # Fast path — valid JSON as-is
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        pass

    # Fix common LLM JSON issues before retrying:
    fixed = content
    # 1. Remove trailing commas before } or ] (with optional whitespace)
    fixed = re.sub(r",\s*([}\]])", r"\1", fixed)
    # 2. Replace single-quoted strings with double-quoted strings
    #    Only when keys/values use single quotes (e.g. {'key': 'value'})
    fixed = re.sub(r"(?<=[\[{,:\s])'([^']*?)'(?=\s*[:,\]}\s])", r'"\1"', fixed)
    # 3. Remove JS-style comments (// ...)
    fixed = re.sub(r"//[^\n]*", "", fixed)
    # 4. Strip trailing content after the outermost JSON structure
    depth = 0
    in_string = False
    escape_next = False
    end_pos = len(fixed)
    for i, ch in enumerate(fixed):
        if escape_next:
            escape_next = False
            continue
        if ch == "\\" and in_string:
            escape_next = True
            continue
        if ch == '"' and not escape_next:
            in_string = not in_string
            continue
        if in_string:
            continue
        if ch in "{[":
            depth += 1
        elif ch in "}]":
            depth -= 1
            if depth == 0:
                end_pos = i + 1
                break
    fixed = fixed[:end_pos]

    try:
        return json.loads(fixed)
    except json.JSONDecodeError:
        # Last resort — log and re-raise with context
        logger.error("json_extract_failed", raw_content=content[:500])
        raise

# Retry decorator for transient AI API errors
_ai_retry = retry(
    retry=retry_if_exception_type((
        openai.APIConnectionError,
        openai.RateLimitError,
        openai.APITimeoutError,
    )),
    stop=stop_after_attempt(settings.AI_RETRY_ATTEMPTS),
    wait=wait_exponential(
        multiplier=2,
        min=settings.AI_RETRY_MIN_WAIT,
        max=settings.AI_RETRY_MAX_WAIT,
    ),
    reraise=True,
)


def _parse_retry_after(exc: openai.RateLimitError) -> float:
    """Extract retry delay from a RateLimitError response body."""
    try:
        body = exc.body
        if isinstance(body, dict):
            # Google Gemini nests retry info in error.details
            details = body.get("error", {}).get("details", [])
            for detail in details:
                if detail.get("@type", "").endswith("RetryInfo"):
                    delay_str = detail.get("retryDelay", "10s")
                    return float(delay_str.rstrip("s"))
            # OpenAI / OpenRouter may include a top-level message
            msg = body.get("error", {}).get("message", "")
            if "retry" in msg.lower():
                import re as _re
                match = _re.search(r"(\d+\.?\d*)\s*s", msg)
                if match:
                    return float(match.group(1))
    except Exception:
        pass
    return 10.0  # sensible default


def _handle_rate_limit(exc: openai.RateLimitError) -> AIRateLimitError:
    """Convert an OpenAI SDK RateLimitError into our AIRateLimitError."""
    retry_after = _parse_retry_after(exc)
    provider_name = settings.AI_PROVIDER.capitalize()
    return AIRateLimitError(retry_after=retry_after, provider=provider_name)

logger = structlog.get_logger()

# ---------------------------------------------------------------------------
# AI client setup (one-time, provider-aware)
# ---------------------------------------------------------------------------

_PROVIDER_CONFIG: dict[str, dict[str, Any]] = {
    "openrouter": {
        "api_key": settings.OPENROUTER_API_KEY,
        "base_url": "https://openrouter.ai/api/v1",
    },
    "google": {
        "api_key": settings.GOOGLE_API_KEY,
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
    },
    "openai": {
        "api_key": settings.OPENAI_API_KEY,
    },
}

_raw_client = openai.AsyncOpenAI(**_PROVIDER_CONFIG.get(settings.AI_PROVIDER, {}))

# Wrap with Opik tracing if enabled
if settings.OPIK_ENABLED:
    try:
        from opik.integrations.openai import track_openai
        client = track_openai(_raw_client)
    except Exception:
        logger.warning("opik_tracking_init_failed")
        client = _raw_client
else:
    client = _raw_client


# ---------------------------------------------------------------------------
# Recipe Generation
# ---------------------------------------------------------------------------


@_ai_retry
async def generate_recipe(prompt: str) -> dict:
    """Generate a structured recipe from a natural-language prompt."""
    start = time.time()
    try:
        response = await client.chat.completions.create(
            model=settings.AI_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are a professional chef and recipe writer. "
                        "Generate a detailed recipe based on the user's request. "
                        "Return valid JSON with keys: name, description, cuisine_type, "
                        "prep_time_minutes, cook_time_minutes, servings, difficulty "
                        "(easy|medium|hard), ingredients (list of {name, quantity, unit}), "
                        "instructions (list of {step, text})."
                    ),
                },
                {"role": "user", "content": prompt},
            ],
            max_tokens=3000,
            response_format={"type": "json_object"},
            timeout=float(settings.AI_REQUEST_TIMEOUT),
        )
        result = _extract_json(response.choices[0].message.content)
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
        logger.error("generate_recipe_failed", error=str(exc))
        raise


# ---------------------------------------------------------------------------
# Text Parsing
# ---------------------------------------------------------------------------


@_ai_retry
async def parse_recipe_text(raw_text: str) -> dict:
    """Parse unstructured recipe text into a structured recipe."""
    start = time.time()
    try:
        response = await client.chat.completions.create(
            model=settings.AI_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Extract the recipe from the provided text. "
                        "Return valid JSON with keys: name, description, cuisine_type, "
                        "prep_time_minutes, cook_time_minutes, servings, difficulty "
                        "(easy|medium|hard), ingredients (list of {name, quantity, unit}), "
                        "instructions (list of {step, text}). "
                        "If no recipe is found, return {\"error\": \"no_recipe_found\"}."
                    ),
                },
                {"role": "user", "content": raw_text},
            ],
            max_tokens=3000,
            response_format={"type": "json_object"},
            timeout=float(settings.AI_REQUEST_TIMEOUT),
        )
        result = _extract_json(response.choices[0].message.content)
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
        logger.error("parse_recipe_text_failed", error=str(exc))
        raise


# ---------------------------------------------------------------------------
# Recipe Q&A (RAG over single recipe)
# ---------------------------------------------------------------------------


def _format_recipe_for_context(recipe) -> str:
    """Serialize recipe fields into a compact LLM-readable string."""
    ingredients = "\n".join(
        f"- {i.get('quantity', '')} {i.get('unit', '')} {i.get('name', '')}"
        for i in (recipe.ingredients or [])
    )
    instructions = "\n".join(
        f"{idx + 1}. {step.get('text', '')}"
        for idx, step in enumerate(recipe.instructions or [])
    )
    return (
        f"Name: {recipe.name}\n"
        f"Cuisine: {recipe.cuisine_type}\n"
        f"Prep: {recipe.prep_time_minutes}min | Cook: {recipe.cook_time_minutes}min | Serves: {recipe.servings}\n"
        f"Difficulty: {recipe.difficulty}\n\n"
        f"Ingredients:\n{ingredients}\n\n"
        f"Instructions:\n{instructions}"
    )


_QA_SYSTEM_PROMPT = """\
You are a helpful cooking assistant. You receive a recipe and a user message.
You MUST classify the user's intent and respond with the correct JSON structure.

INTENT 1 — INFORMATIONAL (questions, tips, nutrition, substitution suggestions):
The user asks a question about the recipe but does NOT want it changed yet.
Respond with:
{"answer": "Your helpful answer here", "action": null, "updates": null}

INTENT 2 — RECIPE MODIFICATION (scale servings, substitute ingredient, adjust times):
The user wants to CHANGE the recipe. You must compute the new values.
Respond with:
{"answer": "Brief summary of what changed", "action": "update_recipe", "updates": {<changed fields>}}

The "updates" object MUST use these EXACT field names (only include fields that changed):
- "servings": integer
- "prep_time_minutes": integer
- "cook_time_minutes": integer
- "difficulty": "easy" or "medium" or "hard"
- "ingredients": [{"name": "...", "quantity": "...", "unit": "..."}, ...]
- "instructions": [{"step": 1, "text": "..."}, {"step": 2, "text": "..."}, ...]

CRITICAL RULES:
- When scaling: recompute ALL ingredient quantities proportionally and include the FULL ingredients list.
- "quantity" must be a STRING (e.g. "0.5", "2", "1/2"), never a number.
- "step" must be an INTEGER starting from 1.
- When substituting an ingredient, include the FULL ingredients list with the replacement.
- In your "answer", describe the changes so the user can decide whether to apply them.
- Do NOT invent information not derivable from the recipe.

EXAMPLE — scaling from 4 servings to 2:
{"answer": "Scaled to 2 servings. All quantities halved.", "action": "update_recipe", "updates": {"servings": 2, "ingredients": [{"name": "flour", "quantity": "125", "unit": "g"}, {"name": "sugar", "quantity": "50", "unit": "g"}]}}

EXAMPLE — informational question:
{"answer": "You can substitute butter with coconut oil at a 1:1 ratio for a dairy-free version.", "action": null, "updates": null}
"""


@_ai_retry
async def recipe_qa(recipe, question: str) -> dict:
    """Smart Q&A — answers questions OR proposes recipe modifications.

    Returns a dict with:
      - answer: str — always present, shown in chat
      - action: "update_recipe" | null — if a modification is proposed
      - updates: dict | null — the changed recipe fields (only if action == "update_recipe")
    """
    start = time.time()
    recipe_context = _format_recipe_for_context(recipe)
    try:
        response = await client.chat.completions.create(
            model=settings.AI_MODEL,
            messages=[
                {"role": "system", "content": _QA_SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": f"Recipe:\n{recipe_context}\n\nUser message: {question}",
                },
            ],
            max_tokens=2000,
            response_format={"type": "json_object"},
            timeout=float(settings.AI_REQUEST_TIMEOUT),
        )
        result = _extract_json(response.choices[0].message.content)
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
        logger.error("recipe_qa_failed", error=str(exc))
        raise


_NUTRITION_SYSTEM_PROMPT = """\
Estimate nutritional content per serving. Return ONLY this JSON (no extra text):
{"per_serving":{"calories":0,"protein_g":0,"carbs_g":0,"fat_g":0,"fiber_g":0,"sugar_g":0},"micros":{"sodium_mg":0,"potassium_mg":0,"vitamin_c_mg":0,"calcium_mg":0,"iron_mg":0},"disclaimer":"..."}
Replace 0 with your estimates. Use integers for calories, floats for grams/mg. Keep disclaimer under 15 words."""


@_ai_retry
async def estimate_nutrition(recipe) -> dict:
    """AI-estimated macros and micros per serving for a recipe."""
    start = time.time()
    recipe_context = _format_recipe_for_context(recipe)
    try:
        response = await client.chat.completions.create(
            model=settings.AI_MODEL,
            messages=[
                {"role": "system", "content": _NUTRITION_SYSTEM_PROMPT},
                {"role": "user", "content": recipe_context},
            ],
            max_tokens=400,
            response_format={"type": "json_object"},
            timeout=float(settings.AI_REQUEST_TIMEOUT),
        )
        result = _extract_json(response.choices[0].message.content)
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
        logger.error("estimate_nutrition_failed", error=str(exc))
        raise


# ---------------------------------------------------------------------------
# Image-to-Recipe
# ---------------------------------------------------------------------------


@_ai_retry
async def image_to_recipe(image_bytes: bytes, mime_type: str) -> dict:
    """Extract a structured recipe from an image via vision LLM."""
    if settings.AI_PROVIDER == "openai":
        raise ValueError("GPT-4o-mini does not support vision — use openrouter or google")

    start = time.time()
    b64 = base64.b64encode(image_bytes).decode()
    try:
        response = await client.chat.completions.create(
            model=settings.AI_MODEL,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:{mime_type};base64,{b64}"},
                        },
                        {
                            "type": "text",
                            "text": (
                                "Extract the recipe from this image. "
                                "Return valid JSON with keys: name, description, cuisine_type, "
                                "prep_time_minutes, cook_time_minutes, servings, difficulty "
                                "(easy|medium|hard), ingredients (list of {name, quantity, unit}), "
                                "instructions (list of {step, text}). "
                                "If this is not a recipe image, return {\"error\": \"not_a_recipe\"}."
                            ),
                        },
                    ],
                }
            ],
            max_tokens=3000,
            response_format={"type": "json_object"},
            timeout=float(settings.AI_REQUEST_TIMEOUT + 15),  # vision is slower
        )
        result = _extract_json(response.choices[0].message.content)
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
        logger.error("image_to_recipe_failed", error=str(exc))
        raise
