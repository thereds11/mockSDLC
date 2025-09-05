from __future__ import annotations
from fastapi.testclient import TestClient
import pytest

from app.main import app
from app.schemas_agents import TaskPlan
from app import agents_pm

@pytest.fixture
def client():
    return TestClient(app)

@pytest.fixture(autouse=True)
def mock_pm(monkeypatch):
    def _fake_plan(req: str):
        return TaskPlan(
            summary="Demo",
            tasks=[
                {
                    "title": "Scaffold",
                    "description": "folders",
                    "priority": "high",
                    "estimates": {"hours": 4},
                    "dependencies": [],
                },
                {
                    "title": "Feature",
                    "description": "implement",
                    "priority": "medium",
                    "estimates": {"hours": 8},
                    "dependencies": ["Scaffold"],
                },
            ],
        )
    monkeypatch.setattr(agents_pm, "plan_from_requirements", _fake_plan)
    yield

def test_run_pipeline_happy(client):
    res = client.post("/runs/start", json={"project_id": 1, "requirements": "Build demo"})
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["step"] == "done"
    assert data["pm_plan"] and len(data["pm_plan"]["tasks"]) == 2
    assert data["arch_spec"]["status"] == "skipped"
    assert data["dev_artifact"]["status"] == "skipped"
    assert data["qa_report"]["status"] == "skipped"
