# backend/app/orchestrator.py
from __future__ import annotations

import asyncio
import json
import os
import traceback
from datetime import datetime
from typing import Any, Dict, Optional, List

from pydantic import BaseModel
import uuid
from redis.asyncio import Redis
from sqlalchemy.orm import Session
from langgraph.graph import StateGraph, END

from .schemas_db import RunEventCreate
from .models import RunEvent
from .schemas_agents import TaskPlan, ArchitectureSpec, DevOutput
from .agents_pm import plan_from_requirements
from .agents_architect import generate_architecture_spec
from .agents_developer import generate_dev_artifacts
from .agents_qa import generate_qa_plan
from .qa_runner import run_all_tests
from .artifacts import get_run_artifacts_dir, write_dev_output


async def _safe_publish(redis, channel: str, message: str):
    if not redis:
        return
    try:
        await redis.publish(channel, message)
    except Exception as e:
        # Log, but never crash the run because of pub/sub issues
        print(f"[events] publish failed on {channel}: {e}")
        traceback.print_exc()




# ---------- Orchestration State ----------

class RunState(BaseModel):
    project_id: int
    requirements: str
    constraints: Optional[Dict[str, Any]] = None
    run_id: str

    # Artifacts produced by agents
    pm_plan: Optional[TaskPlan] = None
    arch_spec: Optional[ArchitectureSpec] = None
    dev_artifact: Optional[DevOutput] = None
    qa_report: Optional[dict] = None
    artifact_dir: Optional[str] = None
    artifact_manifest: Optional[List[dict]] = None

    # Collaboration & tracking
    step: str = "start"
    phase: int = 1
    feedback: List[dict] = []
    attempts: int = 0


def _state_to_dict(s: RunState) -> Dict[str, Any]:
    return s.model_dump()

def _dict_to_state(d: Dict[str, Any]) -> RunState:
    if d.get("pm_plan") and not isinstance(d["pm_plan"], TaskPlan):
        d["pm_plan"] = TaskPlan.model_validate(d["pm_plan"])
    if d.get("arch_spec") and not isinstance(d["arch_spec"], ArchitectureSpec):
        d["arch_spec"] = ArchitectureSpec.model_validate(d["arch_spec"])
    if d.get("dev_artifact") and not isinstance(d["dev_artifact"], DevOutput):
        d["dev_artifact"] = DevOutput.model_validate(d["dev_artifact"])
    return RunState.model_validate(d)

# add near the top, below _dict_to_state(...)
def _carry(s: RunState, **updates) -> Dict[str, Any]:
    """Return a state dict that preserves existing fields and applies updates."""
    base = s.model_dump()
    base.update(updates)
    return base

# ---------- Event emission (persist + publish) ----------

async def emit_event(db: Session, redis: Redis, evt: RunEventCreate) -> RunEvent:
    row = RunEvent(
        project_id=evt.project_id,
        agent=evt.agent,
        event_type=evt.event_type,
        payload=evt.payload or {},
        timestamp=datetime.utcnow(),
    )
    db.add(row)
    db.commit()
    db.refresh(row)

    payload = {
        "id": row.id,
        "project_id": row.project_id,
        "agent": row.agent,
        "event_type": row.event_type,
        "payload": row.payload,
        "timestamp": row.timestamp.isoformat() + "Z",
    }
    msg = json.dumps(payload)

    # Allow disabling Redis via env for quick isolation
    if os.getenv("EVENTS_DISABLE_REDIS", "false").lower() not in ("1", "true", "yes"):
        await _safe_publish(redis, f"events:project:{row.project_id}", msg)
        await _safe_publish(redis, "events:all", msg)

    return row


# ---------- Nodes ----------

async def node_pm(state: Dict[str, Any], *, db: Session, redis: Redis) -> Dict[str, Any]:
    s = _dict_to_state(state)

    await emit_event(db, redis, RunEventCreate(
        project_id=s.project_id, agent="PM", event_type="PM_PLAN_STARTED",
        payload={"requirements": s.requirements[:800]},
    ))

    try:
        res = plan_from_requirements(s.requirements)
        plan: TaskPlan = await res if asyncio.iscoroutine(res) else res

        await emit_event(db, redis, RunEventCreate(
            project_id=s.project_id, agent="PM", event_type="PM_PLAN_READY",
            payload={"task_count": len(plan.tasks) if getattr(plan, "tasks", None) else 0, "run_id": s.run_id},
        ))
        await emit_event(db, redis, RunEventCreate(
            project_id=s.project_id, agent="ORCH", event_type="STEP_CHANGED",
            payload={"from": "pm", "to": "arch", "run_id": s.run_id},
        ))
        return _carry(s, pm_plan=plan, step="arch")
    except Exception as e:
        await emit_event(db, redis, RunEventCreate(
            project_id=s.project_id, agent="ORCH", event_type="RUN_FAILED",
            payload={"at": "PM", "error": str(e)},
        ))
        raise


async def node_arch(state: Dict[str, Any], *, db: Session, redis: Redis) -> Dict[str, Any]:
    s = _dict_to_state(state)

    await emit_event(db, redis, RunEventCreate(
        project_id=s.project_id, agent="ARCH", event_type="ARCHITECT_STARTED", payload={
            "requirements_len": len(s.requirements or ""),
            "run_id": s.run_id,
        },
    ))

    try:
        res = generate_architecture_spec(s.requirements, s.constraints, s.pm_plan)
        spec: ArchitectureSpec = await res if asyncio.iscoroutine(res) else res

        await emit_event(db, redis, RunEventCreate(
            project_id=s.project_id, agent="ARCH", event_type="ARCHITECT_COMPLETED", payload={
                "components": len(spec.components) if getattr(spec, "components", None) else 0,
                "decisions": len(spec.decisions) if getattr(spec, "decisions", None) else 0,
                "risks": len(spec.risks) if getattr(spec, "risks", None) else 0,
                "run_id": s.run_id,
            },
        ))
        await emit_event(db, redis, RunEventCreate(
            project_id=s.project_id, agent="ORCH", event_type="STEP_CHANGED",
            payload={"from": "arch", "to": "dev", "run_id": s.run_id},
        ))
        return _carry(s, arch_spec=spec, step="dev")
    except Exception as e:
        await emit_event(db, redis, RunEventCreate(
            project_id=s.project_id, agent="ARCH", event_type="ARCHITECT_FAILED", payload={
                "error": str(e)
            },
        ))
        await emit_event(db, redis, RunEventCreate(
            project_id=s.project_id, agent="ORCH", event_type="RUN_FAILED",
            payload={"at": "ARCH", "error": str(e)},
        ))
        raise

async def node_dev(state: Dict[str, Any], *, db: Session, redis: Redis) -> Dict[str, Any]:
    s = _dict_to_state(state)

    await emit_event(db, redis, RunEventCreate(
        project_id=s.project_id, agent="DEV", event_type="DEV_STARTED", payload={
            "requirements_len": len(s.requirements or ""),
            "run_id": s.run_id,
        },
    ))

    try:
        # Prepare feedback summary for developer in subsequent iterations
        fb_summary = None
        if s.feedback:
            # take last few feedback entries
            last = s.feedback[-3:]
            import json as _json
            fb_summary = _json.dumps(last, ensure_ascii=False)

        res = generate_dev_artifacts(s.requirements, s.arch_spec, s.pm_plan)
        dev: DevOutput = await res if asyncio.iscoroutine(res) else res

        # Write artifacts to disk
        base_dir = get_run_artifacts_dir(s.project_id, s.run_id)
        manifest = write_dev_output(dev, base_dir)
        await emit_event(db, redis, RunEventCreate(
            project_id=s.project_id, agent="ORCH", event_type="ARTIFACTS_WRITTEN", payload={
                "dir": base_dir,
                "files": len(manifest),
                "run_id": s.run_id,
            },
        ))

        await emit_event(db, redis, RunEventCreate(
            project_id=s.project_id, agent="DEV", event_type="DEV_COMPLETED", payload={
                "artifacts": len(dev.artifacts) if getattr(dev, "artifacts", None) else 0,
                "run_id": s.run_id,
            },
        ))
        await emit_event(db, redis, RunEventCreate(
            project_id=s.project_id, agent="ORCH", event_type="STEP_CHANGED",
            payload={"from": "dev", "to": "qa", "run_id": s.run_id},
        ))
        return _carry(s, dev_artifact=dev, artifact_dir=base_dir, artifact_manifest=manifest, step="qa")
    except Exception as e:
        await emit_event(db, redis, RunEventCreate(
            project_id=s.project_id, agent="DEV", event_type="DEV_FAILED", payload={
                "error": str(e)
            },
        ))
        await emit_event(db, redis, RunEventCreate(
            project_id=s.project_id, agent="ORCH", event_type="RUN_FAILED",
            payload={"at": "DEV", "error": str(e)},
        ))
        raise


async def node_qa(state: Dict[str, Any], *, db: Session, redis: Redis) -> Dict[str, Any]:
    s = _dict_to_state(state)

    # Env switch to simulate failure loops now (optional)
    always_fail = os.getenv("QA_ALWAYS_FAIL", "false").lower() in ("1", "true", "yes")

    await emit_event(db, redis, RunEventCreate(
        project_id=s.project_id, agent="QA", event_type="QA_STARTED", payload={
            "artifacts": len(getattr(s.dev_artifact, "artifacts", []) or []),
            "run_id": s.run_id,
        },
    ))

    try:
        res = generate_qa_plan(s.requirements, s.arch_spec, s.dev_artifact)
        plan = await res if asyncio.iscoroutine(res) else res

        # Execute tests (Python and Node) if artifacts present
        exec_summary = None
        exec_pass = None
        if s.artifact_dir:
            try:
                timeout_py = int(os.getenv("QA_PYTEST_TIMEOUT", "60"))
            except ValueError:
                timeout_py = 60
            try:
                timeout_node = int(os.getenv("QA_NODE_TIMEOUT", "90"))
            except ValueError:
                timeout_node = 90
            try:
                results = await run_all_tests(s.artifact_dir, timeout_sec_py=timeout_py, timeout_sec_node=timeout_node)
            except Exception:
                results = []
            if results:
                exec_pass = all(r.passed for r in results)
                exec_summary = {
                    "runners": [
                        {
                            "runner": r.runner,
                            "passed": r.passed,
                            "details": r.details,
                        } for r in results
                    ]
                }
                await emit_event(db, redis, RunEventCreate(
                    project_id=s.project_id, agent="QA", event_type="QA_EXECUTED", payload={**exec_summary, "run_id": s.run_id},
                ))

        # Policy: env override > execution result > plan presence
        if always_fail:
            status = "failed"
        elif exec_pass is not None:
            status = "passed" if exec_pass else "failed"
        else:
            status = "passed" if bool(getattr(plan, "test_cases", [])) else "failed"

        report = {
            "status": status,
            "plan": plan.model_dump(),
        }
        if exec_summary is not None:
            report["execution"] = exec_summary

        if status == "passed":
            await emit_event(db, redis, RunEventCreate(
                project_id=s.project_id, agent="QA", event_type="QA_PASSED", payload={
                    "cases": len(plan.test_cases),
                    "run_id": s.run_id,
                },
            ))
            return _carry(s, qa_report=report, qa_result="passed", step="done")
        else:
            await emit_event(db, redis, RunEventCreate(
                project_id=s.project_id, agent="QA", event_type="QA_FAILED", payload={
                    "cases": len(getattr(plan, "test_cases", []) or []),
                    "run_id": s.run_id,
                },
            ))
            # Build feedback entry for Dev
            fb = {
                "at": "QA",
                "reason": "execution_failed" if exec_pass is False else "insufficient_tests",
                "plan_cases": len(getattr(plan, "test_cases", []) or []),
                "execution": report.get("execution"),
            }
            # Increment attempts and enforce cap
            max_attempts = int(os.getenv("MAX_ATTEMPTS", "3"))
            new_attempts = (s.attempts or 0) + 1
            if new_attempts >= max_attempts:
                await emit_event(db, redis, RunEventCreate(
                    project_id=s.project_id, agent="ORCH", event_type="RUN_FAILED", payload={
                        "at": "QA", "error": f"Max attempts {max_attempts} reached", "run_id": s.run_id
                    },
                ))
                raise RuntimeError(f"Max attempts {max_attempts} reached")

            await emit_event(db, redis, RunEventCreate(
                project_id=s.project_id, agent="ORCH", event_type="STEP_CHANGED",
                payload={"from": "qa", "to": "dev", "run_id": s.run_id},
            ))
            new_feedback = (s.feedback or []) + [fb]
            return _carry(s, qa_report=report, qa_result="failed", step="dev", attempts=new_attempts, feedback=new_feedback)

    except Exception as e:
        await emit_event(db, redis, RunEventCreate(
            project_id=s.project_id, agent="QA", event_type="QA_FAILED", payload={
                "error": str(e)
            },
        ))
        await emit_event(db, redis, RunEventCreate(
            project_id=s.project_id, agent="ORCH", event_type="RUN_FAILED",
            payload={"at": "QA", "error": str(e)},
        ))
        raise


# ---------- Graph builder + runner ----------

def _route_after_qa(state: Dict[str, Any]) -> str:
    # expects 'qa_result' in state from node_qa
    result = state.get("qa_result", "passed")
    return "passed" if result == "passed" else "failed"

def build_graph(db: Session, redis: Redis):
    g = StateGraph(dict)

    # async wrappers that close over db/redis
    async def _pm(st: Dict[str, Any]):  return await node_pm(st, db=db, redis=redis)
    async def _arch(st: Dict[str, Any]): return await node_arch(st, db=db, redis=redis)
    async def _dev(st: Dict[str, Any]):  return await node_dev(st, db=db, redis=redis)
    async def _qa(st: Dict[str, Any]):   return await node_qa(st, db=db, redis=redis)

    g.add_node("pm", _pm)
    g.add_node("arch", _arch)
    g.add_node("dev", _dev)
    g.add_node("qa", _qa)

    g.set_entry_point("pm")
    g.add_edge("pm", "arch")
    g.add_edge("arch", "dev")
    g.add_edge("dev", "qa")
    g.add_conditional_edges("qa", _route_after_qa, {"passed": END, "failed": "dev"})

    return g.compile()


async def run_pipeline(db: Session, redis: Redis, project_id: int, requirements: str, constraints: Optional[Dict[str, Any]] = None) -> RunState:
    init = RunState(project_id=project_id, requirements=requirements, constraints=constraints, step="pm", run_id=str(uuid.uuid4()))
    graph = build_graph(db, redis)

    # Kickoff event
    await emit_event(db, redis, RunEventCreate(
        project_id=project_id, agent="ORCH", event_type="STEP_CHANGED",
        payload={"from": "start", "to": "pm", "run_id": init.run_id},
    ))

    # Invoke without extra config; wrappers carry db/redis
    out: Dict[str, Any] = await graph.ainvoke(_state_to_dict(init))
    final_state = _dict_to_state(out)

    if out.get("qa_result") == "passed" or final_state.step == "done":
        await emit_event(db, redis, RunEventCreate(
            project_id=project_id, agent="ORCH", event_type="RUN_COMPLETED",
            payload={"step": final_state.step, "phase": final_state.phase, "run_id": final_state.run_id},
        ))

    return final_state

