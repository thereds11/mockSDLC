from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from .db import engine, Base
from .events import hub, start_redis_listener, stop_redis_listener
from .routers_projects import router as projects_router
from .routers_tasks import router as tasks_router
from .routers_events import router as events_router
from .routers_agents import router as agents_router
from .routers_clarification import router as clarification_router
from .routers_collaboration import router as collaboration_router
from .routers_enhanced_workflow import router as enhanced_workflow_router
from .llm_client import ollama
from .routers_runs import router as runs_router
from .routers_artifacts import router as artifacts_router
from .routers_runs_history import router as runs_history_router

import json
import sys, asyncio
if sys.platform.startswith("win"):
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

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
app.include_router(agents_router, prefix="/agents", tags=["agents"])
app.include_router(clarification_router, prefix="/api", tags=["clarification"])
app.include_router(collaboration_router, prefix="/api", tags=["collaboration"])
app.include_router(enhanced_workflow_router, prefix="/api", tags=["enhanced-workflow"])
app.include_router(runs_router, prefix="/runs", tags=["runs"])
app.include_router(artifacts_router, prefix="/artifacts", tags=["artifacts"])
app.include_router(runs_history_router, prefix="/runs", tags=["runs-history"])  # history and details under /runs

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

@app.on_event("shutdown")
async def close_clients():
    try:
        await ollama.aclose()
    except Exception:
        pass