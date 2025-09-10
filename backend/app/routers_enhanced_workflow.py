from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from redis.asyncio import Redis
from typing import List

from .db import get_db
from .models import Project, ProjectStatus, Task
from .enhanced_orchestrator import run_enhanced_workflow
from .routers_runs import get_redis

router = APIRouter()

@router.post("/projects/{project_id}/workflow/start")
async def start_enhanced_workflow(
    project_id: int,
    db: Session = Depends(get_db),
    redis: Redis = Depends(get_redis)
):
    """Start the enhanced multi-agent workflow"""
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(404, "Project not found")
    
    if project.is_active:
        raise HTTPException(400, "This project is already running")
    
    # Check if another project is active
    active_project = db.query(Project).filter(
        Project.is_active == True,
        Project.id != project_id
    ).first()
    
    if active_project:
        raise HTTPException(400, f"Another project (#{active_project.id}: {active_project.title}) is currently active. Only one project can run at a time.")
    
    try:
        result = await run_enhanced_workflow(db, redis, project_id)
        return {
            "status": "workflow_started",
            "project_id": project_id,
            "result": result
        }
    except Exception as e:
        raise HTTPException(500, f"Workflow failed: {str(e)}")

@router.get("/projects/{project_id}/workflow/status")
def get_workflow_status(
    project_id: int,
    db: Session = Depends(get_db)
):
    """Get current workflow status"""
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(404, "Project not found")
    
    # Get task statistics
    tasks = db.query(Task).filter(Task.project_id == project_id).all()
    task_stats = {
        "total": len(tasks),
        "backlog": len([t for t in tasks if t.status.value == "Backlog"]),
        "in_progress": len([t for t in tasks if t.status.value == "InProgress"]),
        "in_qa": len([t for t in tasks if t.status.value == "InQA"]),
        "done": len([t for t in tasks if t.status.value == "Done"]),
        "blocked": len([t for t in tasks if t.status.value == "Blocked"])
    }
    
    # Calculate progress
    progress_percentage = (task_stats["done"] / task_stats["total"] * 100) if task_stats["total"] > 0 else 0
    
    return {
        "project_id": project.id,
        "title": project.title,
        "status": project.status.value,
        "current_phase": project.current_phase,
        "is_active": project.is_active,
        "task_statistics": task_stats,
        "progress_percentage": round(progress_percentage, 1),
        "client_ready": project.status == ProjectStatus.DONE
    }

@router.get("/projects/active")
def get_active_project(db: Session = Depends(get_db)):
    """Get currently active project"""
    active_project = db.query(Project).filter(Project.is_active == True).first()
    
    if not active_project:
        return {"active_project": None}
    
    return {
        "active_project": {
            "id": active_project.id,
            "title": active_project.title,
            "status": active_project.status.value,
            "current_phase": active_project.current_phase,
            "created_at": active_project.created_at.isoformat()
        }
    }

@router.post("/projects/{project_id}/workflow/stop")
def stop_workflow(
    project_id: int,
    db: Session = Depends(get_db)
):
    """Stop the workflow (emergency stop)"""
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(404, "Project not found")
    
    if not project.is_active:
        raise HTTPException(400, "Project is not currently active")
    
    project.is_active = False
    db.commit()
    
    return {
        "status": "workflow_stopped",
        "project_id": project_id,
        "message": "Workflow has been stopped"
    }

@router.get("/projects/{project_id}/delivery/status")
def get_delivery_status(
    project_id: int,
    db: Session = Depends(get_db)
):
    """Check if project is ready for delivery"""
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(404, "Project not found")
    
    # Check if all tasks are done
    incomplete_tasks = db.query(Task).filter(
        Task.project_id == project_id,
        Task.status != "Done"
    ).all()
    
    is_deliverable = (
        project.status == ProjectStatus.DONE and
        len(incomplete_tasks) == 0 and
        project.current_phase in ["delivery", "completed"]
    )
    
    return {
        "project_id": project.id,
        "title": project.title,
        "is_deliverable": is_deliverable,
        "status": project.status.value,
        "current_phase": project.current_phase,
        "incomplete_tasks": len(incomplete_tasks),
        "incomplete_task_titles": [t.title for t in incomplete_tasks[:5]]  # First 5
    }

@router.post("/projects/{project_id}/delivery/prepare")
async def prepare_delivery(
    project_id: int,
    db: Session = Depends(get_db),
    redis: Redis = Depends(get_redis)
):
    """Prepare project for client delivery"""
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(404, "Project not found")
    
    if project.status != ProjectStatus.DONE:
        raise HTTPException(400, "Project is not completed yet")
    
    # Import here to avoid circular imports
    from .agents_qa import qa_create_delivery_documentation
    
    # Get project summary for documentation
    tasks = db.query(Task).filter(Task.project_id == project_id).all()
    
    project_summary = {
        "title": project.title,
        "requirements": project.client_requirements,
        "total_tasks": len(tasks),
        "completed_tasks": len([t for t in tasks if t.status.value == "Done"]),
        "total_hours": sum(t.actual_hours for t in tasks),
        "team_members": list(set(t.assignee.value for t in tasks))
    }
    
    # Generate delivery documentation
    delivery_doc = await qa_create_delivery_documentation(project_summary)
    
    return {
        "status": "delivery_prepared",
        "project_id": project.id,
        "project_summary": project_summary,
        "delivery_documentation": delivery_doc,
        "download_ready": True
    }