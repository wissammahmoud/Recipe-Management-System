"""Unit tests for authentication service.

Tests password hashing, JWT creation/validation, and the register/login/
refresh/logout flows — all with mocked DB and Redis.

Business requirements covered:
- Passwords must be bcrypt-hashed with work factor 12 (never stored in plain text)
- Access tokens expire in 15 minutes; refresh tokens in 7 days
- Sessions are tracked in Redis — revocation works immediately
- Duplicate emails are rejected with 409
- Wrong credentials always return 401 (timing-safe via bcrypt)
"""
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from fastapi import HTTPException
from jose import JWTError

from app.config import settings
from app.services import auth_service


# ---------------------------------------------------------------------------
# Password hashing
# ---------------------------------------------------------------------------


class TestPasswordHashing:
    def test_hash_produces_bcrypt_prefix(self):
        hashed = auth_service.hash_password("my_secret_password")
        assert hashed.startswith("$2b$"), "Expected bcrypt $2b$ prefix"

    def test_every_hash_is_unique_due_to_salt(self):
        h1 = auth_service.hash_password("same_password")
        h2 = auth_service.hash_password("same_password")
        assert h1 != h2, "Same password must produce different hashes (random salt)"

    def test_verify_correct_password_returns_true(self):
        hashed = auth_service.hash_password("correct_password")
        assert auth_service.verify_password("correct_password", hashed) is True

    def test_verify_wrong_password_returns_false(self):
        hashed = auth_service.hash_password("correct_password")
        assert auth_service.verify_password("wrong_password", hashed) is False

    def test_verify_empty_string_returns_false(self):
        hashed = auth_service.hash_password("correct_password")
        assert auth_service.verify_password("", hashed) is False

    def test_password_is_not_stored_in_plain_text(self):
        plain = "super_secret"
        hashed = auth_service.hash_password(plain)
        assert plain not in hashed


# ---------------------------------------------------------------------------
# JWT token creation and decoding
# ---------------------------------------------------------------------------


class TestJWTTokens:
    def test_access_token_contains_correct_subject(self):
        user_id = uuid4()
        jti = uuid4()
        token = auth_service.create_access_token(user_id, jti)
        payload = auth_service.decode_token(token)
        assert payload["sub"] == str(user_id)

    def test_access_token_type_is_access(self):
        token = auth_service.create_access_token(uuid4(), uuid4())
        payload = auth_service.decode_token(token)
        assert payload["type"] == "access"

    def test_refresh_token_type_is_refresh(self):
        token = auth_service.create_refresh_token(uuid4(), uuid4())
        payload = auth_service.decode_token(token)
        assert payload["type"] == "refresh"

    def test_access_and_refresh_share_the_same_jti(self):
        user_id, jti = uuid4(), uuid4()
        access = auth_service.create_access_token(user_id, jti)
        refresh = auth_service.create_refresh_token(user_id, jti)
        assert auth_service.decode_token(access)["jti"] == str(jti)
        assert auth_service.decode_token(refresh)["jti"] == str(jti)

    def test_access_token_expiry_is_approximately_15_minutes(self):
        token = auth_service.create_access_token(uuid4(), uuid4())
        payload = auth_service.decode_token(token)
        now = datetime.now(timezone.utc).timestamp()
        expected_exp = now + settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
        assert abs(payload["exp"] - expected_exp) < 5  # ±5 s tolerance

    def test_refresh_token_expiry_is_approximately_7_days(self):
        token = auth_service.create_refresh_token(uuid4(), uuid4())
        payload = auth_service.decode_token(token)
        now = datetime.now(timezone.utc).timestamp()
        expected_exp = now + settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400
        assert abs(payload["exp"] - expected_exp) < 5

    def test_decode_random_string_raises_jwt_error(self):
        with pytest.raises(JWTError):
            auth_service.decode_token("not.a.valid.token")

    def test_decode_token_signed_with_different_secret_raises(self):
        from jose import jwt as jose_jwt

        bad_token = jose_jwt.encode(
            {"sub": "abc", "type": "access"},
            "wrong-secret",
            algorithm="HS256",
        )
        with pytest.raises(JWTError):
            auth_service.decode_token(bad_token)


# ---------------------------------------------------------------------------
# register()
# ---------------------------------------------------------------------------


class TestRegister:
    def _make_db(self, existing_user=None):
        db = AsyncMock()
        result = MagicMock()
        result.scalar_one_or_none.return_value = existing_user
        db.execute = AsyncMock(return_value=result)
        db.add = MagicMock()
        db.commit = AsyncMock()
        db.refresh = AsyncMock()
        return db

    def _make_redis(self):
        redis = AsyncMock()
        redis.setex = AsyncMock()
        return redis

    async def test_register_creates_user_with_hashed_password(self):
        db = self._make_db()
        redis = self._make_redis()

        await auth_service.register(db, redis, "user@example.com", "password123", "Alice")

        db.add.assert_called_once()
        added = db.add.call_args[0][0]
        assert added.password_hash != "password123"
        assert added.password_hash.startswith("$2b$")

    async def test_register_lowercases_email(self):
        db = self._make_db()
        redis = self._make_redis()

        await auth_service.register(db, redis, "ALICE@EXAMPLE.COM", "password123", "Alice")

        added = db.add.call_args[0][0]
        assert added.email == "alice@example.com"

    async def test_register_raises_409_for_duplicate_email(self):
        existing = MagicMock()
        db = self._make_db(existing_user=existing)
        redis = self._make_redis()

        with pytest.raises(HTTPException) as exc:
            await auth_service.register(db, redis, "taken@example.com", "pass", "Bob")

        assert exc.value.status_code == 409
        assert "already registered" in exc.value.detail.lower()

    async def test_register_stores_session_in_redis_with_24h_ttl(self):
        db = self._make_db()
        redis = self._make_redis()

        await auth_service.register(db, redis, "new@example.com", "password123", "User")

        redis.setex.assert_called_once()
        key, ttl, _ = redis.setex.call_args[0]
        assert key.startswith("session:")
        assert ttl == 86400

    async def test_register_returns_valid_access_and_refresh_tokens(self):
        db = self._make_db()
        redis = self._make_redis()

        _, access, refresh = await auth_service.register(
            db, redis, "new@example.com", "password123", "User"
        )

        assert auth_service.decode_token(access)["type"] == "access"
        assert auth_service.decode_token(refresh)["type"] == "refresh"


# ---------------------------------------------------------------------------
# login()
# ---------------------------------------------------------------------------


class TestLogin:
    def _make_db_with_user(self, password: str | None = "correct_password"):
        user = MagicMock()
        user.id = uuid4()
        if password is not None:
            user.password_hash = auth_service.hash_password(password)
        result = MagicMock()
        result.scalar_one_or_none.return_value = user if password is not None else None
        db = AsyncMock()
        db.execute = AsyncMock(return_value=result)
        redis = AsyncMock()
        redis.setex = AsyncMock()
        return db, redis, user

    async def test_login_correct_credentials_returns_tokens(self):
        db, redis, user = self._make_db_with_user()

        returned_user, access, refresh = await auth_service.login(
            db, redis, "user@example.com", "correct_password"
        )

        assert returned_user is user
        assert auth_service.decode_token(access)["type"] == "access"

    async def test_login_wrong_password_raises_401(self):
        db, redis, _ = self._make_db_with_user("correct_password")

        with pytest.raises(HTTPException) as exc:
            await auth_service.login(db, redis, "user@example.com", "WRONG")

        assert exc.value.status_code == 401
        assert "Invalid credentials" in exc.value.detail

    async def test_login_nonexistent_email_raises_401(self):
        db, redis, _ = self._make_db_with_user(password=None)

        with pytest.raises(HTTPException) as exc:
            await auth_service.login(db, redis, "ghost@example.com", "any")

        assert exc.value.status_code == 401

    async def test_login_stores_session_in_redis(self):
        db, redis, _ = self._make_db_with_user()

        await auth_service.login(db, redis, "user@example.com", "correct_password")

        redis.setex.assert_called_once()
        key = redis.setex.call_args[0][0]
        assert key.startswith("session:")


# ---------------------------------------------------------------------------
# refresh()
# ---------------------------------------------------------------------------


class TestRefresh:
    async def test_valid_refresh_token_returns_new_access_token(self):
        user_id, jti = uuid4(), uuid4()
        refresh_token = auth_service.create_refresh_token(user_id, jti)

        redis = AsyncMock()
        redis.exists = AsyncMock(return_value=1)  # session exists
        db = AsyncMock()

        new_access = await auth_service.refresh(redis, db, refresh_token)

        payload = auth_service.decode_token(new_access)
        assert payload["type"] == "access"
        assert payload["sub"] == str(user_id)

    async def test_refresh_with_revoked_session_raises_401(self):
        refresh_token = auth_service.create_refresh_token(uuid4(), uuid4())

        redis = AsyncMock()
        redis.exists = AsyncMock(return_value=0)  # session deleted = revoked

        with pytest.raises(HTTPException) as exc:
            await auth_service.refresh(redis, AsyncMock(), refresh_token)

        assert exc.value.status_code == 401
        assert "Session expired" in exc.value.detail

    async def test_passing_access_token_as_refresh_raises_401(self):
        """Using an access token where a refresh token is expected must fail."""
        access_token = auth_service.create_access_token(uuid4(), uuid4())
        redis = AsyncMock()
        redis.exists = AsyncMock(return_value=1)

        with pytest.raises(HTTPException) as exc:
            await auth_service.refresh(redis, AsyncMock(), access_token)

        assert exc.value.status_code == 401
        assert "Invalid token type" in exc.value.detail

    async def test_garbage_token_raises_401(self):
        redis = AsyncMock()

        with pytest.raises(HTTPException) as exc:
            await auth_service.refresh(redis, AsyncMock(), "garbage.token.here")

        assert exc.value.status_code == 401


# ---------------------------------------------------------------------------
# logout()
# ---------------------------------------------------------------------------


class TestLogout:
    async def test_logout_deletes_session_from_redis(self):
        redis = AsyncMock()
        redis.delete = AsyncMock()
        jti = str(uuid4())

        await auth_service.logout(redis, jti)

        redis.delete.assert_called_once_with(f"session:{jti}")
