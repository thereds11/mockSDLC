from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
from .db import get_db
from .models import Task, TaskComment, Project, Role
from .schemas_db import TaskCommentCreate, TaskCommentOut

router = APIRouter()

@router.post("/tasks/{task_id}/comments", response_model=TaskCommentOut, status_code=201)
def add_task_comment(
    task_id: int,
    comment: TaskCommentCreate,
    db: Session = Depends(get_db)
):
    """Add a comment to a task (agent collaboration)"""
    task = db.get(Task, task_id)
    if not task:
        raise HTTPException(404, "Task not found")
    
    task_comment = TaskComment(**comment.model_dump())
    db.add(task_comment)
    db.commit()
    db.refresh(task_comment)
    
    return task_comment

@router.get("/tasks/{task_id}/comments", response_model=List[TaskCommentOut])
def get_task_comments(
    task_id: int,
    db: Session = Depends(get_db)
):
    """Get all comments for a task"""
    task = db.get(Task, task_id)
    if not task:
        raise HTTPException(404, "Task not found")
    
    comments = db.query(TaskComment).filter(
        TaskComment.task_id == task_id
    ).order_by(TaskComment.created_at).all()
    
    return comments

@router.post("/tasks/{task_id}/comments/agent", response_model=TaskCommentOut)
async def agent_comment_on_task(
    task_id: int,
    agent_role: Role,
    comment_content: str,
    comment_type: str = "general",
    db: Session = Depends(get_db)
):
    """Agents automatically comment on tasks during collaboration"""
    task = db.get(Task, task_id)
    if not task:
        raise HTTPException(404, "Task not found")
    
    # Create agent comment with personality
    agent_comment = TaskComment(
        task_id=task_id,
        author_role=agent_role,
        content=comment_content,
        comment_type=comment_type
    )
    
    db.add(agent_comment)
    db.commit()
    db.refresh(agent_comment)
    
    return agent_comment

@router.get("/projects/{project_id}/collaboration/activity")
def get_project_collaboration_activity(
    project_id: int,
    limit: int = 50,
    db: Session = Depends(get_db)
):
    """Get recent collaboration activity across all project tasks"""
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(404, "Project not found")
    
    # Get recent comments on all project tasks
    comments = db.query(TaskComment).join(Task).filter(
        Task.project_id == project_id
    ).order_by(TaskComment.created_at.desc()).limit(limit).all()
    
    activity = []
    for comment in comments:
        activity.append({
            "id": comment.id,
            "task_id": comment.task_id,
            "task_title": comment.task.title,
            "agent": comment.author_role,
            "content": comment.content,
            "comment_type": comment.comment_type,
            "created_at": comment.created_at,
            "action_type": "comment"
        })
    
    return activity

@router.post("/tasks/{task_id}/handoff")
async def handoff_task(
    task_id: int,
    from_agent: Role,
    to_agent: Role,
    handoff_notes: str,
    db: Session = Depends(get_db)
):
    """Handle task handoff between agents with proper collaboration"""
    task = db.get(Task, task_id)
    if not task:
        raise HTTPException(404, "Task not found")
    
    # Update task assignee
    task.assignee = to_agent
    
    # Add handoff comment
    handoff_comment = TaskComment(
        task_id=task_id,
        author_role=from_agent,
        content=f"🔄 **Task handed off to {to_agent.value.title()}**\n\n{handoff_notes}",
        comment_type="handoff"
    )
    
    db.add(handoff_comment)
    db.commit()
    db.refresh(task)
    
    return {
        "status": "handoff_completed",
        "from_agent": from_agent,
        "to_agent": to_agent,
        "task": {
            "id": task.id,
            "title": task.title,
            "assignee": task.assignee
        }
    }

@router.post("/tasks/{task_id}/request_feedback")
async def request_agent_feedback(
    task_id: int,
    requesting_agent: Role,
    target_agents: List[Role],
    feedback_request: str,
    db: Session = Depends(get_db)
):
    """Agent requests feedback from other agents on a task"""
    task = db.get(Task, task_id)
    if not task:
        raise HTTPException(404, "Task not found")
    
    # Add feedback request comment
    target_list = ", ".join([agent.value.title() for agent in target_agents])
    feedback_comment = TaskComment(
        task_id=task_id,
        author_role=requesting_agent,
        content=f"🤝 **Requesting feedback from {target_list}**\n\n{feedback_request}",
        comment_type="feedback_request"
    )
    
    db.add(feedback_comment)
    db.commit()
    db.refresh(feedback_comment)
    
    return {
        "status": "feedback_requested",
        "requesting_agent": requesting_agent,
        "target_agents": target_agents,
        "comment_id": feedback_comment.id
    }