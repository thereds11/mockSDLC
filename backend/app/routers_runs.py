# backend/app/routers_runs.py
from __future__ import annotations

import os, asyncio, sys
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from redis.asyncio import Redis

from .db import get_db
from .orchestrator import run_pipeline, RunState

router = APIRouter()

class RunStartRequest(BaseModel):
    project_id: int = Field(..., ge=1)
    requirements: str = Field(..., min_length=10)
    constraints: dict | None = Field(default=None, description="Optional product stack preferences/constraints")

# ---- Singleton Redis client (module-level) ----
_redis_singleton: Redis | None = None

async def get_redis() -> Redis:
    global _redis_singleton
    if _redis_singleton is None:
        url = os.getenv("REDIS_URL", "redis://localhost:6379/0")
        _redis_singleton = Redis.from_url(url, decode_responses=True)
        # warm connection; ignore errors (server may be offline)
        try:
            await _redis_singleton.ping()
        except Exception:
            pass
    return _redis_singleton

@router.post("/start", response_model=RunState)
async def start_run(
    body: RunStartRequest,
    db: Session = Depends(get_db),
    redis: Redis = Depends(get_redis),
):
    try:
        return await run_pipeline(
            db=db,
            redis=redis,
            project_id=body.project_id,
            requirements=body.requirements,
            constraints=body.constraints,
        )
    except Exception as e:
        # More helpful error detail in dev
        import traceback
        tb = traceback.format_exc()
        print(tb)
        raise HTTPException(status_code=500, detail=f"Run failed: {e}")
