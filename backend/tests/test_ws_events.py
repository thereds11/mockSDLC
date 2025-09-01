# backend/tests/test_ws_events.py
import json
import asyncio
from starlette.testclient import TestClient

from app.main import app
from app.events import hub

def test_ws_broadcast_filters_by_project():
    client = TestClient(app)

    with client.websocket_connect("/ws/events?project_id=123") as ws123, \
         client.websocket_connect("/ws/events?project_id=999") as ws999:

        # 1) Send event for project 123 -> only ws123 should receive
        event_123 = {
            "project_id": 123,
            "agent": "Dev",
            "event_type": "BUILD",
            "payload": {"ref": "abc-123"}
        }
        asyncio.run(hub.broadcast(event_123))

        msg1 = ws123.receive_text()
        data1 = json.loads(msg1)
        assert data1["project_id"] == 123
        assert data1["payload"]["ref"] == "abc-123"

        # 2) Send event for project 999 -> only ws999 should receive
        event_999 = {
            "project_id": 999,
            "agent": "QA",
            "event_type": "CHECKS",
            "payload": {"ok": True, "ref": "xyz-999"}
        }
        asyncio.run(hub.broadcast(event_999))

        msg2 = ws999.receive_text()
        data2 = json.loads(msg2)
        assert data2["project_id"] == 999
        assert data2["payload"]["ref"] == "xyz-999"
