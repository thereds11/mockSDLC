from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import Optional

from .db import get_db
from .runs_history import build_history, get_run_detail

router = APIRouter()

@router.get("/history")
async def list_runs(project_id: int, db: Session = Depends(get_db)):
    return build_history(db, project_id)

@router.get("/{run_id}")
async def run_detail(project_id: int, run_id: str, db: Session = Depends(get_db)):
    data = get_run_detail(db, project_id, run_id)
    if not data:
        raise HTTPException(status_code=404, detail="run not found")
    return data
