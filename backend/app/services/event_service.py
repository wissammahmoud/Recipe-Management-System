"""Event publishing service for real-time WebSocket notifications.

Publishes events to Redis Pub/Sub channels for WebSocket fan-out.
Events are published to `channel:user:{user_id}`.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from uuid import UUID

import structlog

logger = structlog.get_logger()


async def publish_event(
    redis, user_id: UUID | str, event: str, payload: dict
) -> None:
    """Publish an event to a user's Pub/Sub channel."""
    channel = f"channel:user:{user_id}"
    message = json.dumps({
        "event": event,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "payload": payload,
    })
    try:
        await redis.publish(channel, message)
    except Exception as exc:
        logger.warning(
            "event_publish_failed",
            event=event,
            user_id=str(user_id),
            error=str(exc),
        )


async def notify_recipe_shared(
    redis, shared_with_user_id: UUID, recipe_id: UUID, shared_by_user_id: UUID, permission: str
) -> None:
    """Notify a user that a recipe was shared with them."""
    await publish_event(redis, shared_with_user_id, "recipe_shared", {
        "recipe_id": str(recipe_id),
        "shared_by_user_id": str(shared_by_user_id),
        "permission": permission,
    })


async def notify_recipe_updated(
    redis, user_id: UUID, recipe_id: UUID
) -> None:
    """Notify users that a recipe was updated."""
    await publish_event(redis, user_id, "recipe_updated", {
        "recipe_id": str(recipe_id),
    })


async def notify_recipe_deleted(
    redis, user_id: UUID, recipe_id: UUID
) -> None:
    """Notify users that a recipe was deleted."""
    await publish_event(redis, user_id, "recipe_deleted", {
        "recipe_id": str(recipe_id),
    })


async def notify_share_revoked(
    redis, shared_with_user_id: UUID, recipe_id: UUID
) -> None:
    """Notify a user that a share was revoked."""
    await publish_event(redis, shared_with_user_id, "share_revoked", {
        "recipe_id": str(recipe_id),
    })
