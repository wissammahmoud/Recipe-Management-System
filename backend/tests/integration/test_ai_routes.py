"""Integration tests for AI HTTP endpoints.

Uses httpx AsyncClient with mocked DB, Redis, and arq.
Tests the full HTTP request/response cycle including:
- Request validation (min_length, max_length)
- SSRF prevention on URL import
- Daily rate-limit enforcement
- Feature flag gating
- 202 Accepted + job_id on success
- source_url dedup warning response

Business requirements covered:
- POST /api/v1/ai/generate → 202 + job_id
- POST /api/v1/ai/generate exceeds daily limit → 429
- POST /api/v1/ai/generate prompt too short → 422
- POST /api/v1/ai/from-url with private IP → 400 (SSRF)
- POST /api/v1/ai/from-url with HTTP → 400 (non-HTTPS)
- POST /api/v1/ai/from-url with valid URL → 202 + job_id
- POST /api/v1/ai/from-url already imported → 200 + warning
- POST /api/v1/ai/from-image unsupported type → 400
- POST /api/v1/ai/from-image oversized → 400
- All AI endpoints require authentication → 401
"""
from io import BytesIO
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest


# ---------------------------------------------------------------------------
# POST /api/v1/ai/generate
# ---------------------------------------------------------------------------


class TestGenerateRecipeEndpoint:
    async def test_generate_returns_202_with_job_id(self, client, mock_arq):
        mock_arq.enqueue_job = AsyncMock(return_value=MagicMock(job_id="job-abc"))

        resp = await client.post(
            "/api/v1/ai/generate",
            json={"prompt": "A delicious lemon chicken recipe"},
        )

        assert resp.status_code == 202
        assert resp.json()["job_id"] == "job-abc"

    async def test_generate_prompt_too_short_returns_422(self, client):
        resp = await client.post("/api/v1/ai/generate", json={"prompt": "hi"})
        assert resp.status_code == 422

    async def test_generate_prompt_too_long_returns_422(self, client):
        resp = await client.post(
            "/api/v1/ai/generate", json={"prompt": "x" * 1001}
        )
        assert resp.status_code == 422

    async def test_generate_without_auth_returns_401(self, anon_client):
        resp = await anon_client.post(
            "/api/v1/ai/generate",
            json={"prompt": "A delicious recipe"},
        )
        assert resp.status_code == 401

    async def test_generate_exceeds_daily_limit_returns_429(self, client, mock_redis):
        # Simulate counter already at limit
        mock_redis.incr = AsyncMock(return_value=21)

        resp = await client.post(
            "/api/v1/ai/generate",
            json={"prompt": "A delicious recipe for testing limits"},
        )

        assert resp.status_code == 429
        assert "Retry-After" in resp.headers

    async def test_generate_feature_disabled_returns_403(self, client):
        with patch("app.api.routes.ai.settings") as mock_settings:
            mock_settings.FEATURE_AI_GENERATION = False
            resp = await client.post(
                "/api/v1/ai/generate",
                json={"prompt": "A delicious recipe for testing"},
            )
        assert resp.status_code == 403


# ---------------------------------------------------------------------------
# POST /api/v1/ai/from-url
# ---------------------------------------------------------------------------


class TestImportFromUrlEndpoint:
    async def test_import_valid_url_returns_202(self, client, mock_arq, mock_redis, mock_db):
        mock_arq.enqueue_job = AsyncMock(return_value=MagicMock(job_id="url-job-123"))
        mock_redis.incr = AsyncMock(return_value=1)
        mock_db.scalar = AsyncMock(return_value=None)

        resp = await client.post(
            "/api/v1/ai/from-url",
            json={"url": "https://www.example-recipe.com/pasta-carbonara"},
        )

        assert resp.status_code == 202
        assert "job_id" in resp.json()

    async def test_import_http_url_returns_400(self, client):
        resp = await client.post(
            "/api/v1/ai/from-url",
            json={"url": "http://www.example.com/recipe"},
        )
        assert resp.status_code == 400
        assert "https" in resp.json()["detail"].lower()

    async def test_import_private_ip_returns_400(self, client):
        resp = await client.post(
            "/api/v1/ai/from-url",
            json={"url": "https://192.168.1.1/recipe"},
        )
        assert resp.status_code == 400

    async def test_import_localhost_ip_returns_400(self, client):
        resp = await client.post(
            "/api/v1/ai/from-url",
            json={"url": "https://127.0.0.1/recipe"},
        )
        assert resp.status_code == 400

    async def test_import_loopback_hostname_rejected(self, client):
        # Numeric IPv4 loopback — should be caught
        resp = await client.post(
            "/api/v1/ai/from-url",
            json={"url": "https://0.0.0.0/recipe"},
        )
        assert resp.status_code == 400

    async def test_import_existing_url_returns_200_with_warning(
        self, client, mock_db, mock_redis
    ):
        existing_id = uuid4()
        mock_db.scalar = AsyncMock(return_value=existing_id)
        mock_redis.incr = AsyncMock(return_value=1)

        resp = await client.post(
            "/api/v1/ai/from-url",
            json={"url": "https://www.example-recipe.com/pasta-carbonara"},
        )

        assert resp.status_code == 200
        body = resp.json()
        assert body["warning"] == "already_imported"
        assert body["existing_recipe_id"] == str(existing_id)

    async def test_import_without_auth_returns_401(self, anon_client):
        resp = await anon_client.post(
            "/api/v1/ai/from-url",
            json={"url": "https://www.example.com/recipe"},
        )
        assert resp.status_code == 401

    async def test_import_exceeds_daily_limit_returns_429(self, client, mock_redis, mock_db):
        mock_redis.incr = AsyncMock(return_value=21)
        mock_db.scalar = AsyncMock(return_value=None)

        resp = await client.post(
            "/api/v1/ai/from-url",
            json={"url": "https://www.example-recipe.com/new-recipe"},
        )

        assert resp.status_code == 429


# ---------------------------------------------------------------------------
# POST /api/v1/ai/from-image
# ---------------------------------------------------------------------------


class TestImportFromImageEndpoint:
    def _make_image_upload(self, content: bytes = b"fake-jpeg-data", content_type: str = "image/jpeg"):
        return {"file": (BytesIO(content), "recipe.jpg", content_type)}

    async def test_import_image_returns_202(self, client, mock_arq, mock_redis):
        mock_arq.enqueue_job = AsyncMock(return_value=MagicMock(job_id="img-job-456"))
        mock_redis.incr = AsyncMock(return_value=1)
        mock_redis.set = AsyncMock()

        files = {"file": ("recipe.jpg", BytesIO(b"fake-jpeg-data"), "image/jpeg")}
        resp = await client.post("/api/v1/ai/from-image", files=files)

        assert resp.status_code == 202
        assert "job_id" in resp.json()

    async def test_import_image_unsupported_type_returns_400(self, client):
        files = {"file": ("recipe.gif", BytesIO(b"fake-gif-data"), "image/gif")}
        resp = await client.post("/api/v1/ai/from-image", files=files)
        assert resp.status_code == 400

    async def test_import_image_too_large_returns_400(self, client, mock_redis):
        mock_redis.incr = AsyncMock(return_value=1)
        # 10 MB + 1 byte
        large_data = b"x" * (10 * 1024 * 1024 + 1)
        files = {"file": ("recipe.jpg", BytesIO(large_data), "image/jpeg")}
        resp = await client.post("/api/v1/ai/from-image", files=files)
        assert resp.status_code == 400

    async def test_import_image_without_auth_returns_401(self, anon_client):
        files = {"file": ("recipe.jpg", BytesIO(b"fake-jpeg"), "image/jpeg")}
        resp = await anon_client.post("/api/v1/ai/from-image", files=files)
        assert resp.status_code == 401

    async def test_import_image_stores_bytes_in_redis(self, client, mock_redis, mock_arq):
        """Image bytes must be stored in Redis temporarily (not on disk)."""
        mock_redis.incr = AsyncMock(return_value=1)
        mock_redis.set = AsyncMock()
        mock_arq.enqueue_job = AsyncMock(return_value=MagicMock(job_id="img-store-789"))

        image_content = b"fake-jpeg-image-content"
        files = {"file": ("recipe.jpg", BytesIO(image_content), "image/jpeg")}
        await client.post("/api/v1/ai/from-image", files=files)

        # Redis.set must have been called with the image bytes
        assert mock_redis.set.called
        # Verify Redis.set was called at least once (image bytes + mime type stored)
        assert mock_redis.set.call_count >= 1
        # Verify one of the calls passed the image bytes
        all_positional_args = [
            arg for call in mock_redis.set.call_args_list
            for arg in call.args
        ]
        assert image_content in all_positional_args


# ---------------------------------------------------------------------------
# POST /api/v1/ai/parse-text
# ---------------------------------------------------------------------------


class TestParseTextEndpoint:
    async def test_parse_text_returns_202(self, client, mock_arq, mock_redis):
        mock_arq.enqueue_job = AsyncMock(return_value=MagicMock(job_id="parse-job-111"))
        mock_redis.incr = AsyncMock(return_value=1)

        resp = await client.post(
            "/api/v1/ai/parse-text",
            json={"text": "Pasta carbonara: boil pasta, mix with eggs and cheese."},
        )

        assert resp.status_code == 202
        assert resp.json()["job_id"] == "parse-job-111"

    async def test_parse_text_too_short_returns_422(self, client):
        resp = await client.post(
            "/api/v1/ai/parse-text",
            json={"text": "short"},  # < 10 chars
        )
        assert resp.status_code == 422

    async def test_parse_text_without_auth_returns_401(self, anon_client):
        resp = await anon_client.post(
            "/api/v1/ai/parse-text",
            json={"text": "A longer piece of text that meets the minimum length"},
        )
        assert resp.status_code == 401


# ---------------------------------------------------------------------------
# POST /api/v1/ai/recipes/{recipe_id}/qa
# ---------------------------------------------------------------------------


class TestRecipeQAEndpoint:
    async def test_recipe_qa_returns_202(self, client, mock_arq, mock_redis):
        mock_arq.enqueue_job = AsyncMock(return_value=MagicMock(job_id="qa-job-222"))
        mock_redis.incr = AsyncMock(return_value=1)
        recipe_id = str(uuid4())

        resp = await client.post(
            f"/api/v1/ai/recipes/{recipe_id}/qa",
            json={"question": "What ingredients do I need?"},
        )

        assert resp.status_code == 202
        assert resp.json()["job_id"] == "qa-job-222"

    async def test_recipe_qa_question_too_long_returns_422(self, client):
        recipe_id = str(uuid4())
        resp = await client.post(
            f"/api/v1/ai/recipes/{recipe_id}/qa",
            json={"question": "x" * 501},  # > 500 chars
        )
        assert resp.status_code == 422

    async def test_recipe_qa_without_auth_returns_401(self, anon_client):
        recipe_id = str(uuid4())
        resp = await anon_client.post(
            f"/api/v1/ai/recipes/{recipe_id}/qa",
            json={"question": "What do I need?"},
        )
        assert resp.status_code == 401
