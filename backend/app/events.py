# events.py
import asyncio
import json
from typing import Optional, Dict, Any

from fastapi import WebSocket
from starlette.websockets import WebSocketDisconnect
import redis.asyncio as redis
from anyio import to_thread

from .config import settings
from .db import SessionLocal
from .models import RunEvent

# ---- WebSocket Hub (tracks clients + filters) ----

class EventHub:
    def __init__(self) -> None:
        self._clients: dict[WebSocket, Optional[int]] = {}
        self._lock = asyncio.Lock()

    async def register(self, ws: WebSocket, project_id: Optional[int]) -> None:
        await ws.accept()
        async with self._lock:
            self._clients[ws] = project_id

    async def unregister(self, ws: WebSocket) -> None:
        async with self._lock:
            self._clients.pop(ws, None)

    async def broadcast(self, event: Dict[str, Any]) -> None:
        message = json.dumps(event, default=str)
        # Snapshot list to send outside lock
        async with self._lock:
            targets = [ws for ws, pid in self._clients.items()
                       if pid is None or pid == event.get("project_id")]
        # Send
        for ws in targets:
            try:
                await ws.send_text(message)
            except WebSocketDisconnect:
                await self.unregister(ws)

hub = EventHub()

# ---- Redis Connections ----

_redis: Optional[redis.Redis] = None
_pubsub = None

def get_redis() -> redis.Redis:
    global _redis
    if _redis is None:
        _redis = redis.from_url(settings.REDIS_URL, decode_responses=True)
    return _redis

async def publish_event(event: Dict[str, Any]) -> int:
    r = get_redis()
    return await r.publish("runevents", json.dumps(event))

# ---- Persistence ----

def _save_event_to_db(event: Dict[str, Any]) -> int:
    with SessionLocal() as db:
        db_event = RunEvent(
            project_id=event.get("project_id"),
            agent=event["agent"],
            event_type=event["event_type"],
            payload=event["payload"],
        )
        db.add(db_event)
        db.commit()
        db.refresh(db_event)
        return db_event.id

async def save_event_to_db(event: Dict[str, Any]) -> int:
    return await to_thread.run_sync(_save_event_to_db, event)

# ---- Redis -> DB -> WebSocket bridge loop ----

async def start_redis_listener() -> None:
    global _pubsub
    r = get_redis()
    _pubsub = r.pubsub()
    await _pubsub.subscribe("runevents")

    async for msg in _pubsub.listen():
        if msg["type"] != "message":
            continue
        try:
            event = json.loads(msg["data"])
        except json.JSONDecodeError:
            continue
        # Persist then broadcast
        await save_event_to_db(event)
        await hub.broadcast(event)

async def stop_redis_listener() -> None:
    global _pubsub, _redis
    if _pubsub is not None:
        try:
            await _pubsub.unsubscribe("runevents")
            await _pubsub.close()
        except Exception:
            pass
        _pubsub = None
    if _redis is not None:
        try:
            await _redis.aclose()
        except Exception:
            pass
        _redis = None
