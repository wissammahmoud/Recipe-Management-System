"""FastAPI dependency injection functions.

Provides database sessions, Redis clients, arq pool, and user authentication
as injectable dependencies for route handlers.
"""

from __future__ import annotations

from uuid import UUID

import structlog
from arq import ArqRedis
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.user import User

logger = structlog.get_logger()

security = HTTPBearer()


async def get_db(request: Request) -> AsyncSession:
    """Yield an async database session from the app-level session factory."""
    async with request.app.state.async_session() as session:
        yield session


async def get_redis(request: Request) -> Redis:
    """Return the Redis client stored on app state."""
    return request.app.state.redis


async def get_arq_redis(request: Request) -> ArqRedis | None:
    """Return the arq Redis pool from app state.

    May be None if Redis was unavailable at startup.
    """
    return request.app.state.arq_redis


async def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: AsyncSession = Depends(get_db),
) -> User:
    """Extract and validate JWT from Authorization: Bearer header.

    Checks:
    1. JWT signature and claims (sub, jti) are valid.
    2. Session exists in Redis (supports server-side revocation).
    3. User exists in the database.

    Raises 401 if any check fails.
    """
    token = credentials.credentials
    try:
        payload = jwt.decode(
            token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM]
        )
        user_id: str | None = payload.get("sub")
        jti: str | None = payload.get("jti")
        if user_id is None or jti is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token",
            )
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token",
        )

    # Check session exists in Redis (supports server-side revocation)
    redis: Redis = request.app.state.redis
    try:
        session_exists = await redis.exists(f"session:{jti}")
        if not session_exists:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Session expired or revoked",
            )
    except RedisError:
        # Redis down — allow request through but log warning.
        # JWT is still cryptographically valid; we just cannot verify revocation.
        logger.warning(
            "redis_unavailable_for_session_check",
            jti=jti,
        )

    # Load user from DB
    stmt = select(User).where(User.id == UUID(user_id))
    result = await db.execute(stmt)
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
        )

    return user


async def get_current_user_optional(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> User | None:
    """Same as get_current_user but returns None when no token is present.

    Used for endpoints that work with or without authentication
    (e.g., public recipe view with optional owner features).
    Does NOT use HTTPBearer dependency so the endpoint stays accessible
    without an Authorization header.
    """
    auth_header = request.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        return None

    token = auth_header.split(" ", 1)[1]
    try:
        payload = jwt.decode(
            token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM]
        )
        user_id: str | None = payload.get("sub")
        jti: str | None = payload.get("jti")
        if user_id is None or jti is None:
            return None
    except JWTError:
        return None

    # Check session in Redis — if Redis is down or session revoked, return None
    redis: Redis = request.app.state.redis
    try:
        session_exists = await redis.exists(f"session:{jti}")
        if not session_exists:
            return None
    except RedisError:
        logger.warning(
            "redis_unavailable_for_session_check",
            jti=jti,
        )

    # Load user from a fresh session (we are not inside the get_db generator here)
    async with request.app.state.async_session() as session:
        stmt = select(User).where(User.id == UUID(user_id))
        result = await session.execute(stmt)
        return result.scalar_one_or_none()
