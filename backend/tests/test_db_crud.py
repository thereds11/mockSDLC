from fastapi.testclient import TestClient
from app.main import app

def test_project_and_task_crud():
    c = TestClient(app)

    # create project
    pr = c.post("/projects", json={"title":"Demo","client_requirements":"Build something"}).json()
    assert pr["id"] > 0

    # create task
    tr = c.post("/tasks", json={
        "project_id": pr["id"],
        "title": "Draft plan",
        "description": "Initial planning",
        "order": 1
    }).json()
    assert tr["title"] == "Draft plan"

    # list tasks
    lst = c.get(f"/tasks?project_id={pr['id']}").json()
    assert len(lst) == 1

    # patch status + assignee to ensure history
    patched = c.patch(f"/tasks/{tr['id']}", json={"status":"InQA","assignee":"qa"}).json()
    assert patched["status"] == "InQA"
    assert patched["assignee"] == "qa"

    hist = c.get(f"/tasks/{tr['id']}/history").json()
    assert len(hist) >= 1
