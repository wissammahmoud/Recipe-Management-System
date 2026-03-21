"""WebSocket hub with JWT auth and Redis Pub/Sub fan-out.

Each authenticated user gets a dedicated WebSocket connection.
The hub subscribes to Redis Pub/Sub channel `channel:user:{user_id}`
and forwards all events to the client.
"""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone

import structlog
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from jose import JWTError, jwt

from app.config import settings
from app.metrics import websocket_connections

logger = structlog.get_logger()

router = APIRouter()

# Active connections: user_id -> set of WebSocket connections
_active_connections: dict[str, set[WebSocket]] = {}


@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket endpoint with JWT auth on handshake."""
    # Authenticate via query param token
    token = websocket.query_params.get("token")
    if not token:
        await websocket.close(code=4001, reason="Missing token")
        return

    try:
        payload = jwt.decode(
            token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM]
        )
        user_id = payload.get("sub")
        if not user_id:
            await websocket.close(code=4001, reason="Invalid token")
            return
    except JWTError:
        await websocket.close(code=4001, reason="Invalid token")
        return

    await websocket.accept()
    websocket_connections.inc()

    # Track connection
    if user_id not in _active_connections:
        _active_connections[user_id] = set()
    _active_connections[user_id].add(websocket)

    pubsub_task: asyncio.Task | None = None

    try:
        # Send connection acknowledgment — inside try so a race-condition
        # disconnect (code 1006, client closed before ack) is handled cleanly.
        await _send_event(websocket, "connection_ack", {"user_id": user_id})

        logger.info("ws_connected", user_id=user_id)

        # Start Redis Pub/Sub listener
        pubsub_task = asyncio.create_task(
            _redis_listener(websocket, user_id)
        )

        # Keep connection alive; handle incoming messages
        while True:
            data = await websocket.receive_text()
            # Rate limit check for incoming messages
            try:
                redis = websocket.app.state.redis
                rate_key = f"ratelimit:ws:{user_id}"
                count = await redis.incr(rate_key)
                if count == 1:
                    await redis.expire(rate_key, 60)
                if count > 10:
                    await _send_event(websocket, "error", {
                        "code": "RATE_LIMITED",
                        "retry_after": 60,
                    })
                    continue
            except Exception:
                pass  # Graceful degradation if Redis is down

            # Process incoming message (currently just ping/pong)
            try:
                msg = json.loads(data)
                if msg.get("event") == "ping":
                    await _send_event(websocket, "pong", {})
            except json.JSONDecodeError:
                pass

    except WebSocketDisconnect:
        logger.info("ws_disconnected", user_id=user_id)
    except Exception as exc:
        logger.error("ws_error", user_id=user_id, error=str(exc))
    finally:
        if pubsub_task is not None:
            pubsub_task.cancel()
        _active_connections.get(user_id, set()).discard(websocket)
        if user_id in _active_connections and not _active_connections[user_id]:
            del _active_connections[user_id]
        websocket_connections.dec()


async def _redis_listener(websocket: WebSocket, user_id: str) -> None:
    """Subscribe to Redis Pub/Sub and forward events to WebSocket."""
    channel_name = f"channel:user:{user_id}"
    try:
        redis = websocket.app.state.redis
        pubsub = redis.pubsub()
        await pubsub.subscribe(channel_name)
        logger.info("ws_pubsub_subscribed", user_id=user_id, channel=channel_name)

        async for message in pubsub.listen():
            if message["type"] == "message":
                try:
                    await websocket.send_text(message["data"])
                except Exception:
                    break
    except asyncio.CancelledError:
        pass
    except Exception as exc:
        logger.warning("ws_pubsub_error", user_id=user_id, error=str(exc))
    finally:
        try:
            await pubsub.unsubscribe(channel_name)
            await pubsub.close()
        except Exception:
            pass


async def _send_event(
    websocket: WebSocket, event: str, payload: dict
) -> None:
    """Send a JSON event to a WebSocket client."""
    await websocket.send_text(
        json.dumps({
            "event": event,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "payload": payload,
        })
    )
