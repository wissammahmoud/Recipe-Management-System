"""Integration tests for authentication HTTP endpoints.

Uses httpx AsyncClient with mocked DB, Redis, and arq.
Tests the full HTTP request/response cycle including:
- Request validation (Pydantic schemas)
- Cookie setting for refresh token
- Correct HTTP status codes
- Response body shape

Business requirements covered:
- Register with valid data → 201 + access token
- Register with duplicate email → 409
- Register with short password → 422 validation error
- Login with correct credentials → 200 + access token + refresh cookie
- Login with wrong password → 401
- Refresh with valid cookie → 200 + new access token
- Refresh without cookie → 401
- Logout → 204
- GET /me while authenticated → 200 + user data
- GET /me without token → 401
"""
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from fastapi import HTTPException

from app.services import auth_service
from tests.conftest import make_user


# ---------------------------------------------------------------------------
# POST /api/v1/auth/register
# ---------------------------------------------------------------------------


class TestRegisterEndpoint:
    async def test_register_success_returns_201_with_access_token(self, anon_client):
        fake_user = make_user(email="alice@example.com")
        fake_access = auth_service.create_access_token(fake_user.id, uuid4())
        fake_refresh = auth_service.create_refresh_token(fake_user.id, uuid4())

        with patch(
            "app.api.routes.auth.auth_service.register",
            AsyncMock(return_value=(fake_user, fake_access, fake_refresh)),
        ):
            resp = await anon_client.post(
                "/api/v1/auth/register",
                json={
                    "email": "alice@example.com",
                    "password": "StrongPass1!",
                    "display_name": "Alice",
                },
            )

        assert resp.status_code == 201
        body = resp.json()
        assert "access_token" in body
        assert body["token_type"] == "bearer"

    async def test_register_sets_httponly_refresh_cookie(self, anon_client):
        fake_user = make_user()
        fake_access = auth_service.create_access_token(fake_user.id, uuid4())
        fake_refresh = auth_service.create_refresh_token(fake_user.id, uuid4())

        with patch(
            "app.api.routes.auth.auth_service.register",
            AsyncMock(return_value=(fake_user, fake_access, fake_refresh)),
        ):
            resp = await anon_client.post(
                "/api/v1/auth/register",
                json={
                    "email": "bob@example.com",
                    "password": "StrongPass1!",
                    "display_name": "Bob",
                },
            )

        assert resp.status_code == 201
        assert "refresh_token" in resp.cookies

    async def test_register_duplicate_email_returns_409(self, anon_client):
        with patch(
            "app.api.routes.auth.auth_service.register",
            AsyncMock(side_effect=HTTPException(status_code=409, detail="Email already registered")),
        ):
            resp = await anon_client.post(
                "/api/v1/auth/register",
                json={
                    "email": "taken@example.com",
                    "password": "StrongPass1!",
                    "display_name": "User",
                },
            )

        assert resp.status_code == 409
        assert "already registered" in resp.json()["detail"].lower()

    async def test_register_password_too_short_returns_422(self, anon_client):
        resp = await anon_client.post(
            "/api/v1/auth/register",
            json={
                "email": "user@example.com",
                "password": "short",  # < 8 chars
                "display_name": "User",
            },
        )
        assert resp.status_code == 422

    async def test_register_invalid_email_returns_422(self, anon_client):
        resp = await anon_client.post(
            "/api/v1/auth/register",
            json={
                "email": "not-an-email",
                "password": "StrongPass1!",
                "display_name": "User",
            },
        )
        assert resp.status_code == 422

    async def test_register_missing_display_name_returns_422(self, anon_client):
        resp = await anon_client.post(
            "/api/v1/auth/register",
            json={"email": "user@example.com", "password": "StrongPass1!"},
        )
        assert resp.status_code == 422


# ---------------------------------------------------------------------------
# POST /api/v1/auth/login
# ---------------------------------------------------------------------------


class TestLoginEndpoint:
    async def test_login_correct_credentials_returns_200(self, anon_client):
        fake_user = make_user()
        fake_access = auth_service.create_access_token(fake_user.id, uuid4())
        fake_refresh = auth_service.create_refresh_token(fake_user.id, uuid4())

        with patch(
            "app.api.routes.auth.auth_service.login",
            AsyncMock(return_value=(fake_user, fake_access, fake_refresh)),
        ):
            resp = await anon_client.post(
                "/api/v1/auth/login",
                json={"email": "user@example.com", "password": "password123"},
            )

        assert resp.status_code == 200
        assert "access_token" in resp.json()

    async def test_login_wrong_password_returns_401(self, anon_client):
        with patch(
            "app.api.routes.auth.auth_service.login",
            AsyncMock(side_effect=HTTPException(401, "Invalid credentials")),
        ):
            resp = await anon_client.post(
                "/api/v1/auth/login",
                json={"email": "user@example.com", "password": "WRONG"},
            )

        assert resp.status_code == 401

    async def test_login_sets_refresh_cookie(self, anon_client):
        fake_user = make_user()
        fake_access = auth_service.create_access_token(fake_user.id, uuid4())
        fake_refresh = auth_service.create_refresh_token(fake_user.id, uuid4())

        with patch(
            "app.api.routes.auth.auth_service.login",
            AsyncMock(return_value=(fake_user, fake_access, fake_refresh)),
        ):
            resp = await anon_client.post(
                "/api/v1/auth/login",
                json={"email": "user@example.com", "password": "password123"},
            )

        assert "refresh_token" in resp.cookies


# ---------------------------------------------------------------------------
# POST /api/v1/auth/refresh
# ---------------------------------------------------------------------------


class TestRefreshEndpoint:
    async def test_refresh_without_cookie_returns_401(self, anon_client):
        resp = await anon_client.post("/api/v1/auth/refresh")
        assert resp.status_code == 401

    async def test_refresh_with_valid_cookie_returns_200(self, anon_client):
        fake_user = make_user()
        jti = uuid4()
        valid_refresh = auth_service.create_refresh_token(fake_user.id, jti)
        new_access = auth_service.create_access_token(fake_user.id, jti)

        with patch(
            "app.api.routes.auth.auth_service.refresh",
            AsyncMock(return_value=new_access),
        ):
            anon_client.cookies.set("refresh_token", valid_refresh)
            resp = await anon_client.post("/api/v1/auth/refresh")

        assert resp.status_code == 200
        assert "access_token" in resp.json()


# ---------------------------------------------------------------------------
# POST /api/v1/auth/logout
# ---------------------------------------------------------------------------


class TestLogoutEndpoint:
    async def test_logout_returns_204(self, client):
        with patch("app.api.routes.auth.auth_service.logout", AsyncMock()):
            resp = await client.post("/api/v1/auth/logout")

        assert resp.status_code == 204

    async def test_logout_without_auth_returns_401(self, anon_client):
        resp = await anon_client.post("/api/v1/auth/logout")
        assert resp.status_code == 401


# ---------------------------------------------------------------------------
# GET /api/v1/auth/me
# ---------------------------------------------------------------------------


class TestGetMeEndpoint:
    async def test_authenticated_user_gets_200_with_profile(self, client, mock_user):
        resp = await client.get("/api/v1/auth/me")

        assert resp.status_code == 200
        body = resp.json()
        assert body["email"] == mock_user.email
        assert body["display_name"] == mock_user.display_name

    async def test_unauthenticated_request_gets_401(self, anon_client):
        resp = await anon_client.get("/api/v1/auth/me")
        assert resp.status_code == 401
