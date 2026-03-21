"""Authentication route handlers — register, login, refresh, logout, me."""

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db, get_redis
from app.config import settings
from app.models.user import User
from app.schemas.auth import (
    LoginRequest,
    RefreshResponse,
    RegisterRequest,
    TokenResponse,
)
from app.schemas.user import UserResponse
from app.services import auth_service
from app.rate_limit import limiter

router = APIRouter()

# Cookie settings for refresh token
REFRESH_COOKIE_KEY = "refresh_token"
REFRESH_COOKIE_MAX_AGE = settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400  # days → seconds


def _set_refresh_cookie(response: Response, token: str) -> None:
    """Set refresh token as httpOnly secure cookie."""
    response.set_cookie(
        key=REFRESH_COOKIE_KEY,
        value=token,
        httponly=True,
        secure=False,  # Set True in production (HTTPS)
        samesite="lax",
        path="/api/v1/auth",
        max_age=REFRESH_COOKIE_MAX_AGE,
    )


def _clear_refresh_cookie(response: Response) -> None:
    """Clear the refresh token cookie."""
    response.delete_cookie(
        key=REFRESH_COOKIE_KEY,
        path="/api/v1/auth",
    )


@router.post("/register", response_model=TokenResponse, status_code=201)
@limiter.limit("3/minute")
async def register(
    request: Request,
    body: RegisterRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
) -> TokenResponse:
    """Register a new user account."""
    user, access_token, refresh_token = await auth_service.register(
        db, redis, body.email, body.password, body.display_name
    )
    _set_refresh_cookie(response, refresh_token)
    return TokenResponse(access_token=access_token)


@router.post("/login", response_model=TokenResponse)
@limiter.limit("5/minute")
async def login(
    request: Request,
    body: LoginRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
) -> TokenResponse:
    """Authenticate and get access token."""
    user, access_token, refresh_token = await auth_service.login(
        db, redis, body.email, body.password
    )
    _set_refresh_cookie(response, refresh_token)
    return TokenResponse(access_token=access_token)


@router.post("/refresh", response_model=RefreshResponse)
@limiter.limit("10/minute")
async def refresh(
    request: Request,
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
) -> RefreshResponse:
    """Refresh access token using the refresh cookie."""
    refresh_token = request.cookies.get(REFRESH_COOKIE_KEY)
    if not refresh_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="No refresh token",
        )

    new_access = await auth_service.refresh(redis, db, refresh_token)
    return RefreshResponse(access_token=new_access)


@router.post("/logout", status_code=204)
async def logout(
    request: Request,
    response: Response,
    redis: Redis = Depends(get_redis),
    user: User = Depends(get_current_user),
) -> Response:
    """Logout -- revoke session and clear refresh cookie."""
    # Extract jti from the current access token for session revocation
    auth_header = request.headers.get("Authorization", "")
    token = auth_header.split(" ", 1)[1] if " " in auth_header else ""
    try:
        payload = auth_service.decode_token(token)
        jti = payload.get("jti")
        if jti:
            await auth_service.logout(redis, jti)
    except Exception:
        pass  # Best-effort revocation

    _clear_refresh_cookie(response)
    return Response(status_code=204)


@router.get("/me", response_model=UserResponse)
async def get_me(user: User = Depends(get_current_user)) -> UserResponse:
    """Get current authenticated user profile."""
    return user
