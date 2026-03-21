"""Rate limiting configuration using slowapi.

Provides a shared limiter instance and key functions for different
endpoint groups.
"""

from __future__ import annotations

from slowapi import Limiter
from slowapi.util import get_remote_address
from starlette.requests import Request


def _get_user_id_or_ip(request: Request) -> str:
    """Extract user ID from auth header, fall back to IP.

    Used for authenticated rate limiting (general API, refresh).
    """
    auth = request.headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        try:
            from jose import jwt
            from app.config import settings

            payload = jwt.decode(
                auth.split(" ", 1)[1],
                settings.JWT_SECRET,
                algorithms=[settings.JWT_ALGORITHM],
            )
            user_id = payload.get("sub")
            if user_id:
                return user_id
        except Exception:
            pass
    return get_remote_address(request)


limiter = Limiter(
    key_func=_get_user_id_or_ip,
    default_limits=["60/minute"],
    storage_uri="memory://",
)
