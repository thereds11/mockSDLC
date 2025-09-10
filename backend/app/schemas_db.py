from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime
from .models import ProjectStatus, TaskStatus, TaskPriority, Role

# Project schemas
class ProjectCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    client_requirements: str = Field(..., min_length=10)

class ProjectOut(BaseModel):
    id: int
    title: str
    client_requirements: str
    status: ProjectStatus
    is_active: bool
    current_phase: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

# Task schemas
class TaskCreate(BaseModel):
    project_id: int = Field(..., ge=1)
    title: str = Field(..., min_length=1, max_length=200)
    description: str = Field(default="")
    priority: TaskPriority = TaskPriority.MEDIUM
    order: int = Field(default=0)
    status: TaskStatus = TaskStatus.BACKLOG
    assignee: Role = Role.DEVELOPER
    estimated_hours: float = Field(default=0.0, ge=0)
    dependencies: str = Field(default="[]")  # JSON string
    acceptance_criteria: str = Field(default="")

class TaskPatch(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=200)
    description: Optional[str] = None
    priority: Optional[TaskPriority] = None
    order: Optional[int] = None
    status: Optional[TaskStatus] = None
    assignee: Optional[Role] = None
    estimated_hours: Optional[float] = Field(None, ge=0)
    actual_hours: Optional[float] = Field(None, ge=0)
    dependencies: Optional[str] = None
    acceptance_criteria: Optional[str] = None

class TaskOut(BaseModel):
    id: int
    project_id: int
    title: str
    description: str
    priority: TaskPriority
    order: int
    status: TaskStatus
    assignee: Role
    estimated_hours: float
    actual_hours: float
    dependencies: str
    acceptance_criteria: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

# Task Comment schemas
class TaskCommentCreate(BaseModel):
    task_id: int
    author_role: Role
    content: str = Field(..., min_length=1)
    comment_type: str = Field(default="general")

class TaskCommentOut(BaseModel):
    id: int
    task_id: int
    author_role: Role
    content: str
    comment_type: str
    created_at: datetime

    class Config:
        from_attributes = True

# Clarification Message schemas
class ClarificationMessageCreate(BaseModel):
    project_id: int
    sender: str = Field(..., pattern="^(pm|client)$")  # Only PM or client can send
    content: str = Field(..., min_length=1)

class ClarificationMessageOut(BaseModel):
    id: int
    project_id: int
    sender: str
    content: str
    created_at: datetime

    class Config:
        from_attributes = True

# Run Event schemas
class RunEventCreate(BaseModel):
    project_id: Optional[int] = None
    agent: str
    event_type: str
    payload: dict = Field(default_factory=dict)

class RunEventRead(BaseModel):
    id: int
    project_id: Optional[int]
    agent: str
    event_type: str
    payload: dict
    timestamp: datetime

    class Config:
        from_attributes = True

# Enhanced PM workflow schemas
class PMClarificationRequest(BaseModel):
    questions: List[str]
    is_satisfied: bool = False
    next_action: str  # "ask_more", "start_planning", "needs_clarification"

class PMTicketCreationPlan(BaseModel):
    tickets_to_create: List[dict]
    reasoning: str
    estimated_total_hours: float
