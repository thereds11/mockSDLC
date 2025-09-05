from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from .db import get_db
from .models import Project, RunEvent
from .schemas_db import ProjectCreate, ProjectOut

router = APIRouter()

@router.get("", response_model=list[ProjectOut])
def list_projects(db: Session = Depends(get_db)):
    return db.query(Project).order_by(Project.created_at.desc()).all()

@router.post("", response_model=ProjectOut, status_code=201)
def create_project(payload: ProjectCreate, db: Session = Depends(get_db)):
    p = Project(title=payload.title, client_requirements=payload.client_requirements)
    db.add(p); db.commit(); db.refresh(p)
    return p

@router.get("/{project_id}", response_model=ProjectOut)
def get_project(project_id: int, db: Session = Depends(get_db)):
    p = db.get(Project, project_id)
    if not p: raise HTTPException(404, "Project not found")
    return p

@router.delete("/{project_id}", status_code=204)
def delete_project(project_id: int, db: Session = Depends(get_db)):
    p = db.get(Project, project_id)
    if not p:
        raise HTTPException(404, "Project not found")
    # Delete run events for this project
    db.query(RunEvent).filter(RunEvent.project_id == project_id).delete(synchronize_session=False)
    # Deleting project cascades tasks via relationship config
    db.delete(p)
    db.commit()
    return
