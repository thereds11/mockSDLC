import json
from app.db import SessionLocal
from app.models import RunEvent

def test_insert_runevent_roundtrip():
    with SessionLocal() as db:
        e = RunEvent(
            project_id=1,
            agent="QA",
            event_type="ASSERTION",
            payload={"ok": True, "note": "hello"},
        )
        db.add(e)
        db.commit()
        db.refresh(e)

        found = db.query(RunEvent).filter(RunEvent.id == e.id).one()
        assert found.agent == "QA"
        assert found.payload["ok"] is True
