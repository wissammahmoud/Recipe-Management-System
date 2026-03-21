"""Client for the RecipeBERT embedding service (HuggingFace TEI).

The embedding service runs as a Docker Compose service at EMBEDDING_BASE_URL
(default: http://embeddings:80). It produces 768-dim vectors using the
alexdseo/RecipeBERT model.
"""

import httpx
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
)
import structlog

from app.config import settings

logger = structlog.get_logger()


@retry(
    retry=retry_if_exception_type((httpx.ConnectError, httpx.TimeoutException)),
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=10),
    reraise=True,
)
async def embed(text: str) -> list[float]:
    """Call RecipeBERT embedding service. Returns 768-dim vector.

    The service runs at EMBEDDING_BASE_URL (http://embeddings:80 in Docker).
    TEI may return [[float, ...]] or [float, ...] — both formats are handled.
    """
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.post(
            f"{settings.EMBEDDING_BASE_URL}/embed",
            json={"inputs": text},
        )
        resp.raise_for_status()
        data = resp.json()

        # TEI returns a list of embeddings (one per input). We send one input.
        if isinstance(data, list) and len(data) > 0:
            if isinstance(data[0], list):
                return data[0]  # [[float, ...]] -> [float, ...]
            return data  # [float, ...] -> [float, ...]
        return data


def format_recipe_for_embedding(recipe) -> str:
    """Format recipe fields into text suitable for embedding.

    Combines name, description, cuisine type, and ingredient names into
    a single string for the RecipeBERT model.
    """
    parts = [recipe.name or ""]

    if recipe.description:
        parts.append(recipe.description)

    if recipe.cuisine_type:
        parts.append(f"Cuisine: {recipe.cuisine_type}")

    if recipe.ingredients:
        ingredient_names = [
            i.get("name", "") for i in (recipe.ingredients or [])
        ]
        parts.append("Ingredients: " + ", ".join(ingredient_names))

    return " ".join(parts)
