from pydantic import BaseModel, Field
from typing import Any, Optional, Dict
from .models import ProjectStatus, TaskStatus, TaskPriority, Role
from datetime import datetime

class ProjectCreate(BaseModel):
    title: str
    client_requirements: str

class ProjectOut(BaseModel):
    id: int
    title: str
    client_requirements: str
    status: ProjectStatus
    class Config: from_attributes = True

class TaskCreate(BaseModel):
    project_id: int
    title: str
    description: str
    priority: TaskPriority = TaskPriority.MEDIUM
    order: int = 0
    assignee: Role = Role.DEVELOPER

class TaskPatch(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    priority: Optional[TaskPriority] = None
    order: Optional[int] = None
    status: Optional[TaskStatus] = None
    assignee: Optional[Role] = None

class TaskOut(BaseModel):
    id: int
    project_id: int
    title: str
    description: str
    priority: TaskPriority
    order: int
    status: TaskStatus
    assignee: Role
    class Config: from_attributes = True

class RunEventCreate(BaseModel):
    project_id: Optional[int] = None
    agent: str = Field(..., min_length=1)
    event_type: str = Field(..., min_length=1)
    payload: Dict[str, Any]

class RunEventRead(RunEventCreate):
    id: int
    timestamp: datetime

    class Config:
        from_attributes = True  # Pydantic v2 equivalent of orm_mode
