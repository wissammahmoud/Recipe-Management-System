"""Authentication service — password hashing, JWT creation, session management."""

from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

import bcrypt
import structlog
from fastapi import HTTPException, status
from jose import jwt
from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.user import User

logger = structlog.get_logger()


def hash_password(password: str) -> str:
    """Hash a plaintext password using bcrypt (work factor 12)."""
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt(rounds=12)).decode()


def verify_password(plain: str, hashed: str) -> bool:
    """Verify a plaintext password against a bcrypt hash."""
    return bcrypt.checkpw(plain.encode(), hashed.encode())


def create_access_token(user_id: UUID, jti: UUID) -> str:
    """Create a short-lived access JWT (15-min default TTL)."""
    now = datetime.now(timezone.utc)
    expire = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {
        "sub": str(user_id),
        "jti": str(jti),
        "exp": expire,
        "iat": now,
        "type": "access",
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def create_refresh_token(user_id: UUID, jti: UUID) -> str:
    """Create a long-lived refresh JWT (7-day default TTL)."""
    now = datetime.now(timezone.utc)
    expire = now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    payload = {
        "sub": str(user_id),
        "jti": str(jti),
        "exp": expire,
        "iat": now,
        "type": "refresh",
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def decode_token(token: str) -> dict:
    """Decode and validate a JWT. Raises JWTError on failure."""
    return jwt.decode(
        token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM]
    )


async def register(
    db: AsyncSession,
    redis: Redis,
    email: str,
    password: str,
    display_name: str,
) -> tuple[User, str, str]:
    """Register a new user.

    Returns (user, access_token, refresh_token).
    Raises 409 if the email is already taken.
    """
    stmt = select(User).where(User.email == email.lower())
    result = await db.execute(stmt)
    existing = result.scalar_one_or_none()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered",
        )

    user = User(
        email=email.lower(),
        password_hash=hash_password(password),
        display_name=display_name,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)

    # Create session tokens
    jti = uuid4()
    access_token = create_access_token(user.id, jti)
    refresh_token = create_refresh_token(user.id, jti)

    # Store session in Redis (24h TTL)
    await redis.setex(f"session:{jti}", 86400, str(user.id))

    logger.info("user_registered", user_id=str(user.id), email=user.email)
    return user, access_token, refresh_token


async def login(
    db: AsyncSession,
    redis: Redis,
    email: str,
    password: str,
) -> tuple[User, str, str]:
    """Authenticate a user by email and password.

    Returns (user, access_token, refresh_token).
    Raises 401 if credentials are invalid.
    """
    stmt = select(User).where(User.email == email.lower())
    result = await db.execute(stmt)
    user = result.scalar_one_or_none()

    if not user or not verify_password(password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        )

    jti = uuid4()
    access_token = create_access_token(user.id, jti)
    refresh_token = create_refresh_token(user.id, jti)

    await redis.setex(f"session:{jti}", 86400, str(user.id))

    logger.info("user_logged_in", user_id=str(user.id))
    return user, access_token, refresh_token


async def refresh(
    redis: Redis,
    db: AsyncSession,
    refresh_token: str,
) -> str:
    """Validate a refresh token and issue a new access token.

    Raises 401 if the refresh token is invalid or the session is revoked.
    """
    try:
        payload = decode_token(refresh_token)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token",
        )

    if payload.get("type") != "refresh":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token type",
        )

    user_id = payload.get("sub")
    jti = payload.get("jti")

    if not user_id or not jti:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token claims",
        )

    # Check session still exists in Redis
    session_exists = await redis.exists(f"session:{jti}")
    if not session_exists:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired or revoked",
        )

    # Issue new access token with the same jti (same session)
    new_access = create_access_token(UUID(user_id), UUID(jti))
    return new_access


async def logout(redis: Redis, jti: str) -> None:
    """Revoke a session by deleting it from Redis."""
    await redis.delete(f"session:{jti}")
    logger.info("user_logged_out", jti=jti)
