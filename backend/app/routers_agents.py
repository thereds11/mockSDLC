from fastapi import APIRouter, Body
from typing import Optional

from .events import publish_event
from .agents_pm import plan_from_requirements
from .agents_architect import generate_architecture_spec
from .agents_developer import generate_dev_artifacts
from .schemas_agents import TaskPlan, ArchitectureSpec, DevOutput

router = APIRouter()

@router.post("/pm/plan", response_model=TaskPlan)
async def pm_plan(
    requirements: str = Body(..., embed=True, description="Client requirements text"),
    project_id: Optional[int] = Body(default=None, embed=True),
):
    # Emit started
    await publish_event({
        "project_id": project_id,
        "agent": "PM",
        "event_type": "PM_PLAN_STARTED",
        "payload": {"len": len(requirements or "")}
    })

    plan = await plan_from_requirements(requirements)

    # Emit ready
    await publish_event({
        "project_id": project_id,
        "agent": "PM",
        "event_type": "PM_PLAN_READY",
        "payload": plan.model_dump()
    })

    return plan

@router.post("/arch/spec", response_model=ArchitectureSpec)
async def arch_spec(
    requirements: str = Body(..., embed=True, description="Client requirements text"),
    project_id: Optional[int] = Body(default=None, embed=True),
):
    # Emit started
    await publish_event({
        "project_id": project_id,
        "agent": "ARCH",
        "event_type": "ARCHITECT_STARTED",
        "payload": {"len": len(requirements or "")}
    })

    spec = await generate_architecture_spec(requirements)

    # Emit ready
    await publish_event({
        "project_id": project_id,
        "agent": "ARCH",
        "event_type": "ARCHITECT_COMPLETED",
        "payload": {
            "components": len(spec.components),
            "decisions": len(spec.decisions),
            "risks": len(spec.risks)
        }
    })

    return spec

@router.post("/dev/generate", response_model=DevOutput)
async def dev_generate(
    requirements: str = Body(..., embed=True, description="Client requirements text"),
    arch_spec: ArchitectureSpec | None = Body(default=None, embed=True),
    pm_plan: TaskPlan | None = Body(default=None, embed=True),
    project_id: Optional[int] = Body(default=None, embed=True),
):
    await publish_event({
        "project_id": project_id,
        "agent": "DEV",
        "event_type": "DEV_STARTED",
        "payload": {"len": len(requirements or "")}
    })

    out = await generate_dev_artifacts(requirements, arch_spec, pm_plan)

    await publish_event({
        "project_id": project_id,
        "agent": "DEV",
        "event_type": "DEV_COMPLETED",
        "payload": {"artifacts": len(out.artifacts)}
    })

    return out
