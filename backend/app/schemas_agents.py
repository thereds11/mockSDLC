from pydantic import BaseModel, Field
from typing import List, Optional, Literal, Dict, Any
from datetime import datetime

# ---------- PM ----------
class TaskItem(BaseModel):
    title: str = Field(..., min_length=1)
    description: str
    priority: Literal["low", "medium", "high"]
    owner: Literal["PM", "Architect", "Developer", "Designer", "QA"]
    estimates: Dict[str, float] = Field(default_factory=dict)  # {"hours": 4.0}
    dependencies: List[str] = Field(default_factory=list)

class TaskPlan(BaseModel):
    summary: str
    tasks: List[TaskItem]

# ---------- Architect ----------
class Component(BaseModel):
    name: str
    purpose: str
    tech: str
    interfaces: List[str] = Field(default_factory=list)

class ArchitectureSpec(BaseModel):
    overview: str
    components: List[Component]
    risks: List[str] = Field(default_factory=list)
    decisions: List[str] = Field(default_factory=list)

# ---------- Developer ----------
class CodeArtifact(BaseModel):
    path: str          # e.g. "backend/app/routers_tasks.py"
    language: str      # e.g. "python"
    content: str

class DevOutput(BaseModel):
    summary: str
    artifacts: List[CodeArtifact] = Field(default_factory=list)

# ---------- Designer ----------
class DesignAsset(BaseModel):
    name: str                   # e.g. "Login Page Wireframe"
    asset_type: str            # e.g. "wireframe", "mockup", "component", "style-guide"
    description: str           # Description of the design asset
    specifications: Dict[str, Any] = Field(default_factory=dict)  # Design specifications

class DesignOutput(BaseModel):
    summary: str
    design_system: Optional[Dict[str, Any]] = Field(default_factory=dict)  # Colors, fonts, spacing
    assets: List[DesignAsset] = Field(default_factory=list)
    ui_guidelines: List[str] = Field(default_factory=list)

# ---------- QA ----------
class TestCase(BaseModel):
    id: str
    title: str
    steps: List[str]
    expected: str

class QATestPlan(BaseModel):
    scope: str
    test_cases: List[TestCase] = Field(default_factory=list)
