from fastapi.testclient import TestClient
from app.main import app
import json

def test_websocket_echo_ack():
    client = TestClient(app)
    with client.websocket_connect("/ws") as ws:
        ws.send_text(json.dumps({"hello": "world"}))
        data = ws.receive_text()
        payload = json.loads(data)
        assert payload["hello"] == "world"
        assert payload["server"] == "ack"
