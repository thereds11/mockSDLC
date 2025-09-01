# routers_events.py
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional, Any, Dict
from datetime import datetime

from .db import get_db
from .models import RunEvent
from .schemas_db import RunEventCreate, RunEventRead
from .events import publish_event

router = APIRouter()

@router.get("", response_model=List[RunEventRead])
def list_events(
    project_id: Optional[int] = Query(default=None),
    limit: int = 100,
    db: Session = Depends(get_db),
):
    q = db.query(RunEvent).order_by(RunEvent.timestamp.desc())
    if project_id is not None:
        q = q.filter(RunEvent.project_id == project_id)
    rows = q.limit(limit).all()
    return rows

@router.post("/dev/publish", status_code=202)
async def dev_publish(event: RunEventCreate):
    # Broadcast via Redis so the whole pipeline is exercised
    await publish_event(event.model_dump())
    return {"status": "queued"}
