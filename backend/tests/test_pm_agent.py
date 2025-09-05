import json
import httpx
import respx
from starlette.testclient import TestClient
from app.config import settings
from app.main import app

client = TestClient(app)

def test_pm_plan_route_mocks_ollama(monkeypatch):
    # Ensure the AsyncClient will be (re)created under the mock
    from app import llm_client as lc
    lc.ollama._client = None

    # Optional: if you want to avoid Redis during unit test, comment next 3 lines.
    # It’s safe even with Redis running; publish_event will still work.
    async def _noop_publish(event):  # shape-compatible
        return 1
    monkeypatch.setattr("app.routers_agents.publish_event", _noop_publish)

    base = httpx.URL(settings.OLLAMA_BASE_URL)  # e.g. http://127.0.0.1:11434

    # Block any unmocked request so we fail fast instead of hanging
    with respx.mock(assert_all_mocked=True) as router:
        route = router.post(
            url=base.join("/api/chat")  # robust path join
        ).mock(
            return_value=httpx.Response(
                200,
                json={
                    "message": {
                        "role": "assistant",
                        "content": json.dumps({
                            "summary": "Initial plan",
                            "tasks": [
                                {
                                    "title": "Draft PRD",
                                    "description": "Write product requirements",
                                    "priority": "high",
                                    "owner": "PM",
                                    "estimates": {"hours": 4},
                                    "dependencies": []
                                }
                            ]
                        })
                    }
                },
            )
        )

        r = client.post(
            "/agents/pm/plan",
            json={"requirements": "We need a task system with history and websockets", "project_id": 1},
        )

    assert r.status_code == 200, r.text
    data = r.json()
    assert data["summary"] == "Initial plan"
    assert data["tasks"][0]["owner"] == "PM"
