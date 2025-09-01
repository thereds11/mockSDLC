from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from .db import engine, Base
from .routers_projects import router as projects_router
from .routers_tasks import router as tasks_router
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

app.include_router(projects_router)
app.include_router(tasks_router)
