from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import Column, JSON, String, Text, Enum, ForeignKey, Integer, DateTime, func, Boolean
from .db import Base
import enum

class ProjectStatus(str, enum.Enum):
    NEW = "New"
    CLARIFYING = "Clarifying"  # PM asking questions
    PLANNING = "Planning"      # PM creating tickets
    IN_PROGRESS = "InProgress" # Agents working
    IN_REVIEW = "InReview"
    DONE = "Done"

class TaskPriority(str, enum.Enum):
    LOW = "Low"; MEDIUM = "Medium"; HIGH = "High"

class TaskStatus(str, enum.Enum):
    BACKLOG = "Backlog"
    IN_PROGRESS = "InProgress" 
    IN_QA = "InQA"
    DONE = "Done"
    BLOCKED = "Blocked"  # Added blocked status

class Role(str, enum.Enum):
    PM="pm"; ARCHITECT="architect"; DESIGNER="designer"; DEVELOPER="developer"; QA="qa"

class Project(Base):
    __tablename__ = "projects"
    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(200))
    client_requirements: Mapped[str] = mapped_column(Text)
    status: Mapped[ProjectStatus] = mapped_column(Enum(ProjectStatus), default=ProjectStatus.NEW, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False)  # To prevent multiple active projects
    current_phase: Mapped[str] = mapped_column(String(50), default="clarification")  # clarification, planning, execution
    created_at: Mapped["DateTime"] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped["DateTime"] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
    # Relationships
    tasks: Mapped[list["Task"]] = relationship(back_populates="project", cascade="all, delete-orphan")
    clarification_messages: Mapped[list["ClarificationMessage"]] = relationship(back_populates="project", cascade="all, delete-orphan")

class Task(Base):
    __tablename__ = "tasks"
    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text)
    priority: Mapped[TaskPriority] = mapped_column(Enum(TaskPriority), default=TaskPriority.MEDIUM, index=True)
    order: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[TaskStatus] = mapped_column(Enum(TaskStatus), default=TaskStatus.BACKLOG, index=True)
    assignee: Mapped[Role] = mapped_column(Enum(Role), default=Role.DEVELOPER, index=True)
    
    # Enhanced fields for detailed ticket management
    estimated_hours: Mapped[float] = mapped_column(default=0.0)
    actual_hours: Mapped[float] = mapped_column(default=0.0)
    dependencies: Mapped[str] = mapped_column(Text, default="[]")  # JSON array of task IDs
    acceptance_criteria: Mapped[str] = mapped_column(Text, default="")
    
    created_at: Mapped["DateTime"] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped["DateTime"] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    project: Mapped[Project] = relationship(back_populates="tasks")
    history: Mapped[list["TaskHistory"]] = relationship(back_populates="task", cascade="all, delete-orphan")
    comments: Mapped[list["TaskComment"]] = relationship(back_populates="task", cascade="all, delete-orphan")

class ChangeType(str, enum.Enum):
    STATUS="status"; ASSIGNEE="assignee"; FIELD="field"

class TaskHistory(Base):
    __tablename__ = "task_history"
    id: Mapped[int] = mapped_column(primary_key=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("tasks.id", ondelete="CASCADE"), index=True)
    at: Mapped["DateTime"] = mapped_column(DateTime(timezone=True), server_default=func.now())
    by_role: Mapped[Role] = mapped_column(Enum(Role))
    change_type: Mapped[ChangeType] = mapped_column(Enum(ChangeType))
    before: Mapped[str] = mapped_column(Text)
    after: Mapped[str] = mapped_column(Text)

    task: Mapped[Task] = relationship(back_populates="history")

class TaskComment(Base):
    __tablename__ = "task_comments"
    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("tasks.id", ondelete="CASCADE"), index=True)
    author_role: Mapped[Role] = mapped_column(Enum(Role))
    content: Mapped[str] = mapped_column(Text)
    comment_type: Mapped[str] = mapped_column(String(50), default="general")  # general, feedback, question, approval
    created_at: Mapped["DateTime"] = mapped_column(DateTime(timezone=True), server_default=func.now())
    
    task: Mapped[Task] = relationship(back_populates="comments")

class ClarificationMessage(Base):
    __tablename__ = "clarification_messages"
    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    sender: Mapped[str] = mapped_column(String(20))  # 'pm' or 'client'
    content: Mapped[str] = mapped_column(Text)
    created_at: Mapped["DateTime"] = mapped_column(DateTime(timezone=True), server_default=func.now())
    
    project: Mapped[Project] = relationship(back_populates="clarification_messages")

class RunEvent(Base):
    __tablename__ = "runevents"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=True, index=True)
    agent = Column(String, nullable=False)
    event_type = Column(String, nullable=False)
    payload = Column(JSON, nullable=False)
    timestamp = Column(DateTime(timezone=True), server_default=func.now(), index=True)
