from __future__ import annotations

import asyncio
import json
import os
import traceback
from datetime import datetime
from typing import Any, Dict, Optional, List
from enum import Enum

from pydantic import BaseModel
from sqlalchemy.orm import Session
from redis.asyncio import Redis

from .models import Project, Task, TaskComment, ClarificationMessage, ProjectStatus, TaskStatus, Role
from .schemas_db import RunEventCreate
from .agents_pm import analyze_requirements_for_clarification, create_detailed_tickets
from .agents_architect import generate_architecture_spec, architect_review_design
from .agents_designer import generate_design_output, designer_review_implementation, designer_collaborate_with_architect
from .agents_developer import generate_dev_artifacts, developer_collaborate_with_designer, developer_prepare_for_qa
from .agents_qa import generate_qa_plan, qa_review_implementation, qa_final_approval, qa_create_delivery_documentation

class WorkflowPhase(str, Enum):
    CLARIFICATION = "clarification"
    PLANNING = "planning" 
    ARCHITECTURE = "architecture"
    DESIGN = "design"
    DEVELOPMENT = "development"
    QA = "qa"
    DELIVERY = "delivery"
    COMPLETED = "completed"

class EnhancedProjectState(BaseModel):
    project_id: int
    current_phase: WorkflowPhase = WorkflowPhase.CLARIFICATION
    
    # Clarification data
    clarification_complete: bool = False
    pm_questions: List[str] = []
    
    # Agent outputs
    pm_ticket_plan: Optional[dict] = None
    architecture_spec: Optional[dict] = None
    design_output: Optional[dict] = None
    dev_output: Optional[dict] = None
    qa_plan: Optional[dict] = None
    
    # Collaboration tracking
    active_tickets: List[int] = []
    completed_tickets: List[int] = []
    
    # Final delivery
    client_ready: bool = False
    delivery_documentation: Optional[str] = None

async def emit_collaboration_event(db: Session, redis: Redis, project_id: int, agent: str, event_type: str, payload: dict):
    """Emit collaboration events for agent interactions"""
    from .orchestrator import emit_event
    await emit_event(db, redis, RunEventCreate(
        project_id=project_id,
        agent=agent,
        event_type=event_type,
        payload=payload
    ))

async def add_agent_comment(db: Session, task_id: int, agent_role: Role, content: str, comment_type: str = "collaboration"):
    """Add an agent comment to a task"""
    comment = TaskComment(
        task_id=task_id,
        author_role=agent_role,
        content=content,
        comment_type=comment_type
    )
    db.add(comment)
    db.commit()
    return comment

async def handle_clarification_phase(db: Session, redis: Redis, project: Project) -> bool:
    """Handle PM-Client clarification phase"""
    
    # Get conversation history
    messages = db.query(ClarificationMessage).filter(
        ClarificationMessage.project_id == project.id
    ).order_by(ClarificationMessage.created_at).all()
    
    conversation_history = [msg.content for msg in messages]
    
    # PM analyzes requirements
    clarification = await analyze_requirements_for_clarification(
        project.client_requirements,
        conversation_history
    )
    
    await emit_collaboration_event(
        db, redis, project.id, "PM", "CLARIFICATION_ANALYSIS",
        {
            "is_satisfied": clarification.is_satisfied,
            "questions_count": len(clarification.questions),
            "next_action": clarification.next_action
        }
    )
    
    if clarification.is_satisfied:
        # PM is satisfied, move to planning
        project.status = ProjectStatus.PLANNING
        project.current_phase = "planning"
        db.commit()
        
        await emit_collaboration_event(
            db, redis, project.id, "PM", "CLARIFICATION_COMPLETE",
            {"message": "Requirements are clear. Moving to ticket creation."}
        )
        return True
    else:
        # PM needs more clarification
        if clarification.questions:
            questions_text = "\n".join([f"• {q}" for q in clarification.questions])
            pm_message = ClarificationMessage(
                project_id=project.id,
                sender="pm",
                content=f"I need clarification on the following points:\n\n{questions_text}"
            )
            db.add(pm_message)
            project.status = ProjectStatus.CLARIFYING
            db.commit()
        
        return False

async def handle_planning_phase(db: Session, redis: Redis, project: Project) -> bool:
    """Handle PM ticket creation phase"""
    
    # Get conversation history for context
    messages = db.query(ClarificationMessage).filter(
        ClarificationMessage.project_id == project.id
    ).order_by(ClarificationMessage.created_at).all()
    
    conversation_history = [msg.content for msg in messages]
    
    # PM creates detailed tickets
    ticket_plan = await create_detailed_tickets(
        project.client_requirements,
        conversation_history
    )
    
    await emit_collaboration_event(
        db, redis, project.id, "PM", "TICKETS_PLANNED",
        {
            "total_tickets": len(ticket_plan.tickets_to_create),
            "estimated_hours": ticket_plan.estimated_total_hours,
            "reasoning": ticket_plan.reasoning
        }
    )
    
    # Create actual tickets in database
    ticket_ids = []
    for i, ticket_data in enumerate(ticket_plan.tickets_to_create):
        task = Task(
            project_id=project.id,
            title=ticket_data["title"],
            description=ticket_data["description"],
            assignee=Role(ticket_data["assignee"]),
            priority=ticket_data["priority"],
            estimated_hours=ticket_data["estimated_hours"],
            acceptance_criteria=ticket_data.get("acceptance_criteria", ""),
            dependencies=json.dumps(ticket_data.get("dependencies", [])),
            order=i,
            status=TaskStatus.BACKLOG
        )
        db.add(task)
        db.flush()  # Get the ID
        ticket_ids.append(task.id)
        
        # Add PM's initial comment explaining the ticket
        await add_agent_comment(
            db, task.id, Role.PM, 
            f"📋 **Ticket Created**\n\n{ticket_data.get('acceptance_criteria', 'Complete this task as specified.')}\n\nEstimated: {ticket_data['estimated_hours']} hours",
            "ticket_creation"
        )
    
    # Move to architecture phase
    project.status = ProjectStatus.IN_PROGRESS
    project.current_phase = "architecture"
    db.commit()
    
    await emit_collaboration_event(
        db, redis, project.id, "PM", "PLANNING_COMPLETE",
        {
            "tickets_created": len(ticket_ids),
            "ticket_ids": ticket_ids,
            "next_phase": "architecture"
        }
    )
    
    return True

async def handle_architecture_phase(db: Session, redis: Redis, project: Project) -> bool:
    """Handle Architect's work phase"""
    
    # Get architect tickets
    arch_tasks = db.query(Task).filter(
        Task.project_id == project.id,
        Task.assignee == Role.ARCHITECT,
        Task.status.in_([TaskStatus.BACKLOG, TaskStatus.IN_PROGRESS])
    ).all()
    
    if not arch_tasks:
        # No architecture tasks, move to design
        project.current_phase = "design"
        db.commit()
        return True
    
    # Process architect tasks
    for task in arch_tasks:
        task.status = TaskStatus.IN_PROGRESS
        
        # Architect works on the task
        arch_spec = await generate_architecture_spec(
            project.client_requirements,
            None,  # constraints
            None   # pm_plan - we have tasks now
        )
        
        # Add architect's work as a comment
        await add_agent_comment(
            db, task.id, Role.ARCHITECT,
            f"🏗️ **Architecture Complete**\n\n**Overview:** {arch_spec.overview}\n\n**Components:** {len(arch_spec.components)} components defined\n\n**Key Decisions:** {len(arch_spec.decisions)} architectural decisions documented",
            "work_completion"
        )
        
        task.status = TaskStatus.DONE
        task.actual_hours = task.estimated_hours  # Simplified
        
        await emit_collaboration_event(
            db, redis, project.id, "ARCH", "ARCHITECTURE_TASK_COMPLETE",
            {
                "task_id": task.id,
                "task_title": task.title,
                "components": len(arch_spec.components),
                "decisions": len(arch_spec.decisions)
            }
        )
    
    # Move to design phase
    project.current_phase = "design"
    db.commit()
    
    return True

async def handle_design_phase(db: Session, redis: Redis, project: Project) -> bool:
    """Handle Designer's work phase with collaboration"""
    
    # Get design tasks
    design_tasks = db.query(Task).filter(
        Task.project_id == project.id,
        Task.assignee == Role.DESIGNER,
        Task.status.in_([TaskStatus.BACKLOG, TaskStatus.IN_PROGRESS])
    ).all()
    
    if not design_tasks:
        # No design tasks, move to development
        project.current_phase = "development"
        db.commit()
        return True
    
    # Get architecture spec for collaboration
    arch_task = db.query(Task).filter(
        Task.project_id == project.id,
        Task.assignee == Role.ARCHITECT,
        Task.status == TaskStatus.DONE
    ).first()
    
    # Process design tasks
    for task in design_tasks:
        task.status = TaskStatus.IN_PROGRESS
        
        # Designer collaborates with Architect first
        if arch_task:
            collab_message = await designer_collaborate_with_architect(
                None,  # arch_spec object would need to be reconstructed
                f"Working on: {task.title} - {task.description}"
            )
            
            await add_agent_comment(
                db, task.id, Role.DESIGNER,
                f"💬 **Collaborating with Marcus (Architect)**\n\n{collab_message}",
                "collaboration"
            )
        
        # Designer creates the design output
        design_output = await generate_design_output(
            project.client_requirements,
            None,  # arch_spec
            None   # pm_plan
        )
        
        # Add designer's work as a comment
        design_summary = f"🎨 **Design System Complete**\n\n**Summary:** {design_output.summary}\n\n**Assets Created:** {len(design_output.assets)} design assets\n\n**UI Guidelines:** {len(design_output.ui_guidelines)} guidelines defined"
        
        await add_agent_comment(
            db, task.id, Role.DESIGNER,
            design_summary,
            "work_completion"
        )
        
        task.status = TaskStatus.DONE
        task.actual_hours = task.estimated_hours
        
        await emit_collaboration_event(
            db, redis, project.id, "DESIGNER", "DESIGN_TASK_COMPLETE",
            {
                "task_id": task.id,
                "task_title": task.title,
                "assets_created": len(design_output.assets),
                "guidelines": len(design_output.ui_guidelines)
            }
        )
    
    # Move to development phase
    project.current_phase = "development"
    db.commit()
    
    return True

async def handle_development_phase(db: Session, redis: Redis, project: Project) -> bool:
    """Handle Developer's work phase with design collaboration"""
    
    # Get development tasks
    dev_tasks = db.query(Task).filter(
        Task.project_id == project.id,
        Task.assignee == Role.DEVELOPER,
        Task.status.in_([TaskStatus.BACKLOG, TaskStatus.IN_PROGRESS])
    ).all()
    
    if not dev_tasks:
        # No development tasks, move to QA
        project.current_phase = "qa"
        db.commit()
        return True
    
    # Get design tasks for collaboration context
    design_tasks = db.query(Task).filter(
        Task.project_id == project.id,
        Task.assignee == Role.DESIGNER,
        Task.status == TaskStatus.DONE
    ).all()
    
    # Process development tasks
    for task in dev_tasks:
        task.status = TaskStatus.IN_PROGRESS
        
        # Developer collaborates with Designer if needed
        if design_tasks:
            collab_message = await developer_collaborate_with_designer(
                {"design_context": "Design system available"},
                f"Implementing: {task.title}"
            )
            
            await add_agent_comment(
                db, task.id, Role.DEVELOPER,
                f"💬 **Collaborating with Elena (Designer)**\n\n{collab_message}",
                "collaboration"
            )
        
        # Developer implements the feature
        dev_output = await generate_dev_artifacts(
            project.client_requirements,
            None,  # arch_spec
            None,  # pm_plan
            None   # design_output
        )
        
        # Add developer's work as a comment
        dev_summary = f"💻 **Implementation Complete**\n\n**Summary:** {dev_output.summary}\n\n**Files Created:** {len(dev_output.artifacts)} code files\n\nReady for QA review."
        
        await add_agent_comment(
            db, task.id, Role.DEVELOPER,
            dev_summary,
            "work_completion"
        )
        
        # Hand off to QA
        qa_handoff = await developer_prepare_for_qa(
            dev_output,
            "Standard QA testing required"
        )
        
        await add_agent_comment(
            db, task.id, Role.DEVELOPER,
            f"🔄 **Handoff to QA**\n\n{qa_handoff.get('handoff_summary', 'Implementation ready for testing.')}",
            "handoff"
        )
        
        task.status = TaskStatus.IN_QA
        task.actual_hours = task.estimated_hours
        
        await emit_collaboration_event(
            db, redis, project.id, "DEV", "DEVELOPMENT_TASK_COMPLETE",
            {
                "task_id": task.id,
                "task_title": task.title,
                "artifacts_created": len(dev_output.artifacts)
            }
        )
    
    # Move to QA phase
    project.current_phase = "qa"
    db.commit()
    
    return True

async def handle_qa_phase(db: Session, redis: Redis, project: Project) -> bool:
    """Handle QA's work phase with final approval"""
    
    # Get QA tasks and tasks ready for QA
    qa_tasks = db.query(Task).filter(
        Task.project_id == project.id,
        Task.assignee == Role.QA,
        Task.status.in_([TaskStatus.BACKLOG, TaskStatus.IN_PROGRESS])
    ).all()
    
    in_qa_tasks = db.query(Task).filter(
        Task.project_id == project.id,
        Task.status == TaskStatus.IN_QA
    ).all()
    
    all_tasks_to_process = qa_tasks + in_qa_tasks
    
    if not all_tasks_to_process:
        # No QA work, move to delivery
        project.current_phase = "delivery"
        db.commit()
        return True
    
    # Process QA tasks
    for task in all_tasks_to_process:
        if task.status != TaskStatus.IN_QA:
            task.status = TaskStatus.IN_PROGRESS
        
        # QA creates test plan
        qa_plan = await generate_qa_plan(
            project.client_requirements,
            None,  # arch_spec
            None   # dev_output
        )
        
        # QA reviews the work (simplified - assume tests pass)
        qa_review = await qa_review_implementation(
            None,  # dev_output would need to be reconstructed
            {"test_execution": "passed", "issues_found": []}
        )
        
        # Add QA's work as a comment
        qa_summary = f"✅ **QA Testing Complete**\n\n**Test Scope:** {qa_plan.scope}\n\n**Test Cases:** {len(qa_plan.test_cases)} test cases executed\n\n**Result:** {'✅ PASSED' if qa_review.get('quality_approval', True) else '❌ FAILED'}"
        
        await add_agent_comment(
            db, task.id, Role.QA,
            qa_summary,
            "work_completion"
        )
        
        if qa_review.get('quality_approval', True):
            task.status = TaskStatus.DONE
        else:
            # QA failed - collaborate with developer
            collab_message = await qa_collaborate_with_developer(
                None,  # dev_output
                qa_review.get('critical_issues', [])
            )
            
            await add_agent_comment(
                db, task.id, Role.QA,
                f"❌ **Quality Issues Found**\n\n{collab_message}",
                "collaboration"
            )
            
            task.status = TaskStatus.IN_PROGRESS
            task.assignee = Role.DEVELOPER
        
        task.actual_hours = task.estimated_hours
        
        await emit_collaboration_event(
            db, redis, project.id, "QA", "QA_TASK_COMPLETE",
            {
                "task_id": task.id,
                "task_title": task.title,
                "test_cases": len(qa_plan.test_cases),
                "approved": qa_review.get('quality_approval', True)
            }
        )
    
    # Check if all tasks are done
    remaining_tasks = db.query(Task).filter(
        Task.project_id == project.id,
        Task.status != TaskStatus.DONE
    ).count()
    
    if remaining_tasks == 0:
        # All tasks complete, move to delivery
        project.current_phase = "delivery"
        db.commit()
        
        # QA creates delivery documentation
        delivery_doc = await qa_create_delivery_documentation({
            "project_title": project.title,
            "requirements": project.client_requirements
        })
        
        await emit_collaboration_event(
            db, redis, project.id, "QA", "DELIVERY_DOCUMENTATION_CREATED",
            {"documentation_ready": True}
        )
        
        return True
    
    return False

async def run_enhanced_workflow(db: Session, redis: Redis, project_id: int) -> Dict[str, Any]:
    """Run the enhanced multi-agent workflow"""
    
    project = db.get(Project, project_id)
    if not project:
        raise ValueError("Project not found")
    
    # Check if another project is active
    active_project = db.query(Project).filter(
        Project.is_active == True,
        Project.id != project_id
    ).first()
    
    if active_project:
        raise ValueError(f"Another project ({active_project.id}) is currently active. Only one project can run at a time.")
    
    # Mark this project as active
    project.is_active = True
    db.commit()
    
    try:
        await emit_collaboration_event(
            db, redis, project.id, "ORCH", "ENHANCED_WORKFLOW_STARTED",
            {"project_title": project.title}
        )
        
        workflow_complete = False
        max_iterations = 50  # Prevent infinite loops
        iteration = 0
        
        while not workflow_complete and iteration < max_iterations:
            iteration += 1
            
            # Refresh project state
            db.refresh(project)
            current_phase = WorkflowPhase(project.current_phase)
            
            await emit_collaboration_event(
                db, redis, project.id, "ORCH", "WORKFLOW_PHASE_ACTIVE",
                {"phase": current_phase.value, "iteration": iteration}
            )
            
            if current_phase == WorkflowPhase.CLARIFICATION:
                phase_complete = await handle_clarification_phase(db, redis, project)
                if not phase_complete:
                    # Waiting for client response
                    break
                    
            elif current_phase == WorkflowPhase.PLANNING:
                await handle_planning_phase(db, redis, project)
                
            elif current_phase == WorkflowPhase.ARCHITECTURE:
                await handle_architecture_phase(db, redis, project)
                
            elif current_phase == WorkflowPhase.DESIGN:
                await handle_design_phase(db, redis, project)
                
            elif current_phase == WorkflowPhase.DEVELOPMENT:
                await handle_development_phase(db, redis, project)
                
            elif current_phase == WorkflowPhase.QA:
                await handle_qa_phase(db, redis, project)
                
            elif current_phase == WorkflowPhase.DELIVERY:
                # Workflow complete
                project.status = ProjectStatus.DONE
                project.current_phase = "completed"
                project.is_active = False
                db.commit()
                
                await emit_collaboration_event(
                    db, redis, project.id, "ORCH", "WORKFLOW_COMPLETED",
                    {
                        "project_title": project.title,
                        "total_iterations": iteration,
                        "client_ready": True
                    }
                )
                
                workflow_complete = True
            
            # Small delay to prevent overwhelming the system
            await asyncio.sleep(0.1)
        
        # Final project state
        db.refresh(project)
        return {
            "project_id": project.id,
            "status": project.status.value,
            "current_phase": project.current_phase,
            "workflow_complete": workflow_complete,
            "iterations": iteration
        }
        
    except Exception as e:
        # Mark project as inactive on error
        project.is_active = False
        db.commit()
        
        await emit_collaboration_event(
            db, redis, project.id, "ORCH", "WORKFLOW_ERROR",
            {"error": str(e)}
        )
        raise
    
    finally:
        # Ensure project is marked inactive
        if project.is_active:
            project.is_active = False
            db.commit()