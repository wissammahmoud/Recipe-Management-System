---
description: AI feature patterns — Recipe Q&A, HyDE search, image-to-recipe, URL import
globs: backend/**/services/ai*, backend/**/services/search*, backend/**/api/routes/ai*, backend/**/worker*
---

# AI Feature Patterns

## 1. Recipe Q&A (RAG over single recipe)

User asks a question in context of a specific recipe. The recipe itself is the retrieval context — no Milvus needed.

```python
# backend/app/services/ai_service.py

@opik.track
async def recipe_qa(recipe: Recipe, question: str) -> str:
    """RAG Q&A grounded in a single recipe's content."""
    recipe_context = _format_recipe_for_context(recipe)
    response = await client.chat.completions.create(
        model=settings.AI_MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a helpful cooking assistant. Answer the user's question "
                    "based strictly on the recipe provided. If the answer isn't in the "
                    "recipe, say so — do not invent information."
                ),
            },
            {
                "role": "user",
                "content": f"Recipe:\n{recipe_context}\n\nQuestion: {question}",
            },
        ],
        max_tokens=512,
    )
    return response.choices[0].message.content


def _format_recipe_for_context(recipe: Recipe) -> str:
    """Serialize recipe fields into a compact LLM-readable string."""
    ingredients = "\n".join(
        f"- {i['quantity']} {i['unit']} {i['name']}"
        for i in (recipe.ingredients or [])
    )
    instructions = "\n".join(
        f"{idx + 1}. {step['text']}"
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
```

### Endpoint pattern (streaming via WebSocket)
- `POST /api/v1/recipes/{recipe_id}/qa` — enqueues `recipe_qa_task`, returns `job_id`
- Worker streams answer tokens via `channel:user:{uuid}` Pub/Sub
- Frontend receives `ai_job_progress` events (partial text) then `ai_job_complete`

### Rules
- Always call `_require_access` before passing the recipe to `recipe_qa` — respect RLS.
- Cap question length at 500 characters (Pydantic constraint).
- Do NOT stream the full recipe to the client — only the answer.


## 2. HyDE Search (Hypothetical Document Embeddings)

Instead of embedding the raw query, generate a hypothetical recipe description first and embed that. Dramatically improves recall for vague or conceptual queries.

```python
# backend/app/services/search_service.py

@opik.track
async def hyde_embed(query: str) -> list[float]:
    """Generate a hypothetical recipe snippet, then embed it for ANN search."""
    response = await client.chat.completions.create(
        model=settings.AI_MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a recipe writer. Given a description, write a short 2–3 sentence "
                    "recipe summary (name, main ingredients, key technique). "
                    "Be specific and food-domain accurate."
                ),
            },
            {"role": "user", "content": f"Write a recipe summary for: {query}"},
        ],
        max_tokens=100,
    )
    hypothetical_text = response.choices[0].message.content
    return await embed(hypothetical_text)   # embed() from vector/embeddings.py
```

### Integration in the search pipeline

```python
# backend/app/services/search_service.py

async def hybrid_search(query: str, user_id: UUID, page: int, page_size: int):
    # Run PG full-text and embedding in parallel
    pg_task = asyncio.create_task(_pg_fulltext_search(query, user_id))

    if settings.FEATURE_MILVUS_SEARCH:
        if settings.FEATURE_HYDE_SEARCH:
            query_vector = await hyde_embed(query)   # HyDE path
        else:
            query_vector = await embed(query)         # direct embed path
        milvus_task = asyncio.create_task(_milvus_ann_search(query_vector, user_id))

    pg_results = await pg_task
    milvus_results = await milvus_task if settings.FEATURE_MILVUS_SEARCH else []

    return _rrf_merge(pg_results, milvus_results, page, page_size)
```

### Rules
- HyDE adds ~1 LLM call per search; cache the result in Redis `search:{sha256(query+filters)}` (TTL 5 min).
- If the LLM call for HyDE fails, fall back to direct `embed(query)`. Never block search.
- `FEATURE_HYDE_SEARCH` defaults `True` but can be toggled independently of `FEATURE_MILVUS_SEARCH`.


## 3. Image-to-Recipe

Uses the vision capability of Qwen3 VL (or Gemini 2.5 Flash — both are multimodal). User uploads a food photo or pastes a screenshot; the model generates a structured recipe.

**This is also the recommended path for Instagram content** — user screenshots the post, uploads the image, and the vision model reads the recipe directly from the screenshot.

```python
# backend/app/services/ai_service.py
import base64

@opik.track
async def image_to_recipe(image_bytes: bytes, mime_type: str) -> dict:
    """
    Extract a structured recipe from an image.
    Works for food photos, recipe screenshots, Instagram posts, handwritten cards.
    Returns a dict matching RecipeCreate schema.
    """
    b64 = base64.b64encode(image_bytes).decode()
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
        max_tokens=1500,
        response_format={"type": "json_object"},
    )
    return json.loads(response.choices[0].message.content)
```

### Endpoint pattern
- `POST /api/v1/recipes/from-image` — multipart upload, max 10 MB, `image/jpeg` or `image/png`
- Validate file type and size before enqueuing (reject in route layer, not worker)
- Enqueue `ai_image_to_recipe_task(image_bytes=..., user_id=...)` → `202 Accepted`
- Worker calls `image_to_recipe()`, creates recipe draft, pushes `ai_job_complete` via WebSocket

### Rules
- Store image temporarily in Redis (TTL 10 min) keyed by `job_id` — do NOT write to disk in the container.
- Never store the raw image permanently — store only the extracted recipe.
- Supported providers for vision: `openrouter` (Qwen3 VL), `google` (Gemini 2.5 Flash). OpenAI `gpt-4o-mini` does not support vision — log a clear warning and return 503 if `AI_PROVIDER=openai` and image-to-recipe is called.
- Cap uploaded image at 10 MB server-side.


## 4. URL-to-Recipe Import

Single endpoint handles **all** URL types — social media and regular websites — using different extraction paths dispatched by URL domain.

**Social media (Instagram, TikTok):** Uses [Supadata API](https://supadata.ai) to fetch post metadata + full description. The post caption typically contains the complete recipe (ingredients + method). Thumbnail URL is used as the recipe cover image.

**Regular recipe websites:** Tries Schema.org JSON-LD first (fast, zero LLM tokens), falls back to LLM text extraction.

```python
# backend/app/services/url_import_service.py
import httpx
import json
from urllib.parse import urlparse
from bs4 import BeautifulSoup

_HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; RecipeBot/1.0; +https://github.com/your-repo)"
}

_SOCIAL_DOMAINS = {
    "instagram.com", "www.instagram.com",
    "tiktok.com", "www.tiktok.com",
}

def _is_social_url(url: str) -> bool:
    return (urlparse(url).hostname or "") in _SOCIAL_DOMAINS


@opik.track
async def import_recipe_from_url(url: str) -> dict:
    """
    Dispatch to social or web extraction path based on URL domain.
    Returns dict matching RecipeCreate schema + source_url.
    """
    if _is_social_url(url):
        return await _import_from_social(url)
    return await _import_from_web(url)


# --- Social media path (Supadata API) ---

@opik.track
async def _import_from_social(url: str) -> dict:
    """
    Fetch Instagram/TikTok post metadata via Supadata API.
    The post description contains the recipe text (ingredients + method).
    Thumbnail is used as the recipe cover image.
    """
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.get(
            "https://api.supadata.ai/v1/metadata",
            headers={"x-api-key": settings.SUPADATA_API_KEY},
            params={"url": url},
        )
        resp.raise_for_status()
        data = resp.json()

    description = data.get("description", "").strip()
    if not description:
        raise HTTPException(422, detail="No recipe content found in this post.")

    author_name = (data.get("author") or {}).get("displayName", "")
    thumbnail_url = (data.get("media") or {}).get("thumbnailUrl")

    # LLM structures the raw caption into RecipeCreate schema
    result = await _llm_extract_recipe(description, source_url=url)

    # Enrich with social metadata
    if thumbnail_url:
        result.setdefault("image_url", thumbnail_url)
    if author_name and not result.get("description"):
        result["description"] = f"Recipe by {author_name}."

    return result


# --- Web scraping path (BeautifulSoup + optional LLM) ---

@opik.track
async def _import_from_web(url: str) -> dict:
    """
    1. Fetch page via httpx (15s timeout, follow redirects)
    2. Try schema.org/Recipe JSON-LD (fast path — zero LLM tokens)
    3. Fall back to LLM text extraction (slow path)
    """
    async with httpx.AsyncClient(
        timeout=15.0, follow_redirects=True, headers=_HEADERS
    ) as client:
        resp = await client.get(url)
        resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "html.parser")

    # Fast path: structured data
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


def _parse_schema_recipe(data: dict) -> dict:
    """Map schema.org/Recipe fields to RecipeCreate schema."""
    ...


@opik.track
async def _llm_extract_recipe(text: str, source_url: str) -> dict:
    response = await ai_client.chat.completions.create(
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
                    "If no recipe is found, return {\"error\": \"no_recipe_found\"}."
                ),
            },
            {"role": "user", "content": text},
        ],
        max_tokens=1500,
        response_format={"type": "json_object"},
    )
    result = json.loads(response.choices[0].message.content)
    result["source_url"] = source_url
    return result
```

### Endpoint pattern
- `POST /api/v1/recipes/from-url` — body: `{"url": "https://..."}`
- **SSRF validation and source_url dedup run synchronously in the route handler** (before `202`).
- Enqueue `ai_parse_url_task(url=..., user_id=...)` → `202 Accepted`
- Worker calls `import_recipe_from_url()`, creates recipe draft, pushes `ai_job_complete` via WebSocket

### Security — SSRF Prevention (mandatory, runs in route handler)

```python
import ipaddress
from urllib.parse import urlparse

def _validate_import_url(url: str) -> None:
    """Block SSRF: reject private IPs, localhost, non-HTTPS.
    Call this synchronously in the route handler before enqueuing.
    """
    parsed = urlparse(url)
    if parsed.scheme != "https":
        raise HTTPException(400, "Only HTTPS URLs are supported")
    host = parsed.hostname or ""
    try:
        addr = ipaddress.ip_address(host)
        if addr.is_private or addr.is_loopback or addr.is_link_local:
            raise HTTPException(400, "URL not allowed")
    except ValueError:
        pass  # hostname, not IP — allow (DNS resolves later)
    # NOTE: Instagram/TikTok are NOT blocked here.
    # They are handled via Supadata API (not direct fetch), so SSRF is not a concern.
```

### source_url deduplication (runs in route handler, before enqueue)

```python
# backend/app/api/routes/ai.py  (inside the route handler, after SSRF check)
existing = await db.scalar(
    select(Recipe.id).where(
        Recipe.source_url == body.url,
        Recipe.user_id == user.id,
        Recipe.deleted_at.is_(None),
    )
)
if existing:
    # Warn but do not block — URL content may have changed since last import
    # Return the existing recipe id so the frontend can offer to view it
    return JSONResponse(
        status_code=200,
        content={"warning": "already_imported", "existing_recipe_id": str(existing)},
    )
```

### Rules
- **SSRF validation runs in the route handler** — never defer to the worker.
- **source_url dedup** runs in the route handler and returns `200 {warning, existing_recipe_id}` rather than blocking; the user can choose to re-import.
- Social path (`_import_from_social`) requires `SUPADATA_API_KEY` in env. If missing, return `503`.
- Use `BeautifulSoup` (`beautifulsoup4` + `lxml` parser) for web HTML parsing.
- Schema.org path uses zero LLM tokens — prefer it. Only fall back to LLM if JSON-LD absent.
- `source_url` is stored on the Recipe model (read-only after import, shown in recipe detail).
- Rate-limit URL imports under the general AI daily cap (`ratelimit:ai:{uuid}`, 20/day).
- Add `beautifulsoup4` and `lxml` to `backend/pyproject.toml` dependencies.
- `SUPADATA_API_KEY` must come from env — never hardcode.

### Supadata API
- Endpoint: `GET https://api.supadata.ai/v1/metadata?url={url}`
- Auth: `x-api-key` header
- Returns: `description` (full caption with recipe), `media.thumbnailUrl`, `author.displayName`, `tags`, `stats`
- The `description` field from Instagram/TikTok posts that contain recipes includes full ingredient lists and method steps — pass this directly to `_llm_extract_recipe`.
