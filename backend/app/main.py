from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from .db import engine, Base
from .events import hub, start_redis_listener, stop_redis_listener
from .routers_projects import router as projects_router
from .routers_tasks import router as tasks_router
from .routers_events import router as events_router
import json

app = FastAPI(title="Multi-Agent SDLC Backend", version="0.2.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_methods=["*"], allow_headers=["*"], allow_credentials=True,
)

class Health(BaseModel): status: str

@app.on_event("startup")
def _startup():
    # For safety, we rely on Alembic for real migrations (next section).
    # This ensures the DB is reachable.
    with engine.connect() as _:
        pass

@app.get("/health", response_model=Health)
async def health(): return Health(status="ok")

@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket):
    await ws.accept()
    try:
        while True:
            payload = json.loads(await ws.receive_text())
            payload["server"] = "ack"
            await ws.send_json(payload)
    except WebSocketDisconnect:
        return

app.include_router(projects_router, prefix="/projects", tags=["projects"])
app.include_router(tasks_router, prefix="/tasks", tags=["tasks"])
app.include_router(events_router, prefix="/events", tags=["events"])

@app.websocket("/ws/events")
async def ws_events(websocket: WebSocket, project_id: int | None = Query(default=None)):
    await hub.register(websocket, project_id)
    try:
        # keep alive; clients may optionally send pings
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        await hub.unregister(websocket)

# ---- App lifecycle: start/stop Redis bridge ----
@app.on_event("startup")
async def on_startup():
    # Fire-and-forget background listener
    app.state.redis_listener_task = app.loop.create_task(start_redis_listener()) if hasattr(app, "loop") \
        else __import__("asyncio").create_task(start_redis_listener())

@app.on_event("shutdown")
async def on_shutdown():
    await stop_redis_listener()
    # Cancel listener task if still running
    task = getattr(app.state, "redis_listener_task", None)
    if task:
        task.cancel()

