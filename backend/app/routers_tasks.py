from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from .db import get_db
from .models import Task, Project, TaskHistory, ChangeType, Role
from .schemas_db import TaskCreate, TaskPatch, TaskOut
import json

router = APIRouter(prefix="/tasks", tags=["tasks"])

@router.get("", response_model=list[TaskOut])
def list_tasks(project_id: int, db: Session = Depends(get_db)):
    return db.query(Task).filter(Task.project_id == project_id).order_by(Task.order).all()

@router.post("", response_model=TaskOut, status_code=201)
def create_task(payload: TaskCreate, db: Session = Depends(get_db)):
    if not db.get(Project, payload.project_id):
        raise HTTPException(404, "Project not found")
    t = Task(**payload.model_dump())
    db.add(t); db.commit(); db.refresh(t)
    return t

@router.patch("/{task_id}", response_model=TaskOut)
def patch_task(task_id: int, payload: TaskPatch, db: Session = Depends(get_db)):
    t = db.get(Task, task_id)
    if not t: raise HTTPException(404, "Task not found")
    before = {k: getattr(t, k) for k in ["title","description","priority","order","status","assignee"]}

    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(t, k, v)

    db.add(t); db.commit(); db.refresh(t)

    after = {k: getattr(t, k) for k in before.keys()}
    # Decide change type
    change_type = ChangeType.FIELD
    if before["status"] != after["status"]:
        change_type = ChangeType.STATUS
    elif before["assignee"] != after["assignee"]:
        change_type = ChangeType.ASSIGNEE

    hist = TaskHistory(
        task_id=t.id,
        by_role=Role.PM,  # for now; later we'll capture actual actor/agent
        change_type=change_type,
        before=json.dumps(before, default=str),
        after=json.dumps(after, default=str),
    )
    db.add(hist); db.commit()
    return t

@router.get("/{task_id}/history")
def get_history(task_id: int, db: Session = Depends(get_db)):
    if not db.get(Task, task_id):
        raise HTTPException(404, "Task not found")
    return db.query(TaskHistory).filter(TaskHistory.task_id == task_id).order_by(TaskHistory.id).all()
