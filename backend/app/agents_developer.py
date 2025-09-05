from typing import Optional, Union
import json

from .config import settings
from .llm_client import ollama
from .schemas_agents import DevOutput, ArchitectureSpec, TaskPlan

DEV_SYSTEM = """
You are the Developer agent. Return ONLY valid JSON matching this schema:

{
  "summary": string,
  "artifacts": [
    { "path": string, "language": string, "content": string }
  ]
}

Rules:
- JSON only. No markdown or comments.
- For artifacts, include realistic minimal code that compiles or runs (where sensible) but keep content concise.
- Use the architecture and plan context to decide which files to scaffold first.
- Ensure each artifact has: path, language, content.
- Prefer small, focused artifacts over massive files.
"""


def _context_block(requirements: str,
                    arch: Optional[Union[ArchitectureSpec, dict]],
                    plan: Optional[TaskPlan]) -> str:
    arch_json = None
    if arch is not None:
        if isinstance(arch, ArchitectureSpec):
            arch_json = json.dumps(arch.model_dump(), ensure_ascii=False)
        elif isinstance(arch, dict):
            arch_json = json.dumps(arch, ensure_ascii=False)
    plan_summary = None
    if plan is not None:
        try:
            plan_summary = plan.summary
        except Exception:
            plan_summary = None

    parts = [
        f"Requirements:\n{requirements.strip()}\n",
    ]
    if arch_json:
        parts.append(f"ArchitectureSpec (JSON):\n{arch_json}\n")
    if plan_summary:
        parts.append(f"PM Plan Summary:\n{plan_summary}\n")
    parts.append(
        "Output contract: Return JSON only with keys: summary, artifacts[]. Each artifact has path, language, content."
    )
    return "\n\n".join(parts)


async def generate_dev_artifacts(
    requirements: str,
    arch_spec: Optional[Union[ArchitectureSpec, dict]] = None,
    pm_plan: Optional[TaskPlan] = None,
) -> DevOutput:
    model = settings.DEV_MODEL
    user = _context_block(requirements, arch_spec, pm_plan)
    return await ollama.chat_json(
        model=model,
        system=DEV_SYSTEM,
        user=user,
        schema=DevOutput,
    )
