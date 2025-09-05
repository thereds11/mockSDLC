from __future__ import annotations

from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session
from .models import RunEvent


def _status_from_events(events: List[RunEvent]) -> str:
    has_failed = any(e.event_type == "RUN_FAILED" for e in events)
    has_completed = any(e.event_type == "RUN_COMPLETED" for e in events)
    if has_failed and not has_completed:
        return "failed"
    if has_completed:
        return "passed"
    return "running"


def _first_ts(events: List[RunEvent]):
    return min(e.timestamp for e in events) if events else None


def _last_ts(events: List[RunEvent]):
    return max(e.timestamp for e in events) if events else None


def build_history(db: Session, project_id: int) -> List[Dict[str, Any]]:
    q = (
        db.query(RunEvent)
        .filter(RunEvent.project_id == project_id)
        .order_by(RunEvent.timestamp.asc())
    )
    rows: List[RunEvent] = q.all()
    by_run: Dict[str, List[RunEvent]] = {}

    for e in rows:
        payload = e.payload or {}
        run_id = payload.get("run_id")
        if not run_id:
            continue
        by_run.setdefault(run_id, []).append(e)

    out: List[Dict[str, Any]] = []
    for rid, events in by_run.items():
        status = _status_from_events(events)
        started_at = _first_ts(events)
        finished_at = _last_ts(events) if status != "running" else None
        # Try artifact dir from ARTIFACTS_WRITTEN
        art_evt = next((e for e in events if e.event_type == "ARTIFACTS_WRITTEN"), None)
        artifact_dir = (art_evt.payload or {}).get("dir") if art_evt else None
        # counts
        dev_completed = next((e for e in reversed(events) if e.agent == "DEV" and e.event_type == "DEV_COMPLETED"), None)
        artifacts = (dev_completed.payload or {}).get("artifacts") if dev_completed else None
        qa_executed = next((e for e in reversed(events) if e.event_type == "QA_EXECUTED"), None)
        qa_runners = (qa_executed.payload or {}).get("runners") if qa_executed else None

        out.append({
            "run_id": rid,
            "status": status,
            "started_at": started_at.isoformat() if started_at else None,
            "finished_at": finished_at.isoformat() if finished_at else None,
            "artifact_dir": artifact_dir,
            "artifact_count": artifacts,
            "qa_runners": qa_runners,
        })

    # Newest first
    out.sort(key=lambda x: x["started_at"] or "", reverse=True)
    return out


def get_run_detail(db: Session, project_id: int, run_id: str) -> Optional[Dict[str, Any]]:
    q = (
        db.query(RunEvent)
        .filter(RunEvent.project_id == project_id)
        .order_by(RunEvent.timestamp.asc())
    )
    rows: List[RunEvent] = q.all()
    events = [e for e in rows if (e.payload or {}).get("run_id") == run_id]
    if not events:
        return None
    hist = build_history(db, project_id)
    head = next((h for h in hist if h["run_id"] == run_id), None)
    return {
        **(head or {"run_id": run_id}),
        "events": [
            {
                "id": e.id,
                "agent": e.agent,
                "event_type": e.event_type,
                "payload": e.payload,
                "timestamp": e.timestamp.isoformat() if e.timestamp else None,
            }
            for e in events
        ]
    }
