from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
from .db import get_db
from .models import Project, ClarificationMessage, ProjectStatus
from .schemas_db import ClarificationMessageCreate, ClarificationMessageOut, PMClarificationRequest
from .agents_pm import analyze_requirements_for_clarification, create_detailed_tickets

router = APIRouter()

@router.post("/projects/{project_id}/clarification/ask", response_model=PMClarificationRequest)
async def pm_ask_clarification(
    project_id: int,
    db: Session = Depends(get_db)
):
    """PM analyzes project requirements and asks clarification questions"""
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(404, "Project not found")
    
    # Get conversation history
    messages = db.query(ClarificationMessage).filter(
        ClarificationMessage.project_id == project_id
    ).order_by(ClarificationMessage.created_at).all()
    
    conversation_history = [msg.content for msg in messages]
    
    # PM analyzes and asks questions
    clarification = await analyze_requirements_for_clarification(
        project.client_requirements, 
        conversation_history
    )
    
    # If PM has questions, add them to the conversation
    if not clarification.is_satisfied and clarification.questions:
        questions_text = "\n".join([f"• {q}" for q in clarification.questions])
        pm_message = ClarificationMessage(
            project_id=project_id,
            sender="pm",
            content=f"I need clarification on the following points:\n\n{questions_text}"
        )
        db.add(pm_message)
        
        # Update project status
        project.status = ProjectStatus.CLARIFYING
        project.current_phase = "clarification"
        db.commit()
        db.refresh(pm_message)
    
    elif clarification.is_satisfied:
        # PM is satisfied, move to planning
        project.status = ProjectStatus.PLANNING
        project.current_phase = "planning" 
        db.commit()
    
    return clarification

@router.post("/projects/{project_id}/clarification/respond", response_model=ClarificationMessageOut)
async def client_respond_clarification(
    project_id: int,
    message: ClarificationMessageCreate,
    db: Session = Depends(get_db)
):
    """Client responds to PM's clarification questions"""
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(404, "Project not found")
    
    if project.status != ProjectStatus.CLARIFYING:
        raise HTTPException(400, "Project is not in clarification phase")
    
    # Validate sender
    if message.sender != "client":
        raise HTTPException(400, "Only client can respond to clarification")
    
    client_message = ClarificationMessage(**message.model_dump())
    db.add(client_message)
    db.commit()
    db.refresh(client_message)
    
    return client_message

@router.get("/projects/{project_id}/clarification/messages", response_model=List[ClarificationMessageOut])
def get_clarification_messages(
    project_id: int,
    db: Session = Depends(get_db)
):
    """Get all clarification messages for a project"""
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(404, "Project not found")
    
    messages = db.query(ClarificationMessage).filter(
        ClarificationMessage.project_id == project_id
    ).order_by(ClarificationMessage.created_at).all()
    
    return messages

@router.post("/projects/{project_id}/clarification/finalize")
async def finalize_clarification(
    project_id: int,
    db: Session = Depends(get_db)
):
    """Finalize clarification and have PM create tickets"""
    project = db.get(Project, project_id)
    if not project:
        raise HTTPException(404, "Project not found")
    
    # Get conversation history
    messages = db.query(ClarificationMessage).filter(
        ClarificationMessage.project_id == project_id
    ).order_by(ClarificationMessage.created_at).all()
    
    conversation_history = [msg.content for msg in messages]
    
    # Have PM create detailed tickets
    ticket_plan = await create_detailed_tickets(
        project.client_requirements,
        conversation_history
    )
    
    # Update project status
    project.status = ProjectStatus.PLANNING
    project.current_phase = "planning"
    db.commit()
    
    return {
        "status": "clarification_finalized",
        "ticket_plan": ticket_plan.model_dump(),
        "message": "PM will now create detailed tickets for the team"
    }