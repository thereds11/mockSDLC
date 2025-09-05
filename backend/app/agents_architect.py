from typing import Any, Optional, Dict
from .config import settings
from .llm_client import ollama
from .schemas_agents import ArchitectureSpec, TaskPlan

ARCH_SYSTEM = """
You are the Architect agent for a product. Produce ONLY valid JSON matching this exact schema:
{
  "overview": string,
  "components": [
    { "name": string, "purpose": string, "tech": string, "interfaces": string[] }
  ],
  "risks": string[],
  "decisions": string[]
}

Rules:
- Keys must match exactly.
- Arrays must be arrays even for a single item.
- No markdown, no commentary — JSON only.
- Keep strings concise.
- Choose technologies appropriate for the product requirements, unless preferences/constraints are provided.
"""

def _arch_user_block(requirements: str, constraints: Optional[Dict[str, Any]], pm_plan: Optional[TaskPlan]) -> str:
    parts = [f"Requirements:\n{requirements.strip()}\n"]
    if constraints:
        import json as _json
        parts.append("Constraints (JSON):\n" + _json.dumps(constraints, ensure_ascii=False) + "\n")
    if pm_plan:
        try:
            parts.append(f"PM Plan Summary:\n{pm_plan.summary}\n")
        except Exception:
            pass
    parts.append("Output contract: return JSON with keys: overview, components[], risks[], decisions[]")
    return "\n\n".join(parts)


async def generate_architecture_spec(requirements: str, constraints: Optional[Dict[str, Any]] = None, pm_plan: Optional[TaskPlan] = None) -> ArchitectureSpec:
    model = settings.ARCH_MODEL
    user = _arch_user_block(requirements, constraints, pm_plan)
    return await ollama.chat_json(
        model=model,
        system=ARCH_SYSTEM,
        user=user,
        schema=ArchitectureSpec,
    )
