from pydantic import BaseModel
from typing import Optional
from .models import ProjectStatus, TaskStatus, TaskPriority, Role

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
