from typing import Optional, Union
import json

from .config import settings
from .llm_client import ollama
from .schemas_agents import QATestPlan, DevOutput, ArchitectureSpec

QA_SYSTEM = """
You are the QA agent. Return ONLY valid JSON matching this schema:
{
  "scope": string,
  "test_cases": [
    {"id": string, "title": string, "steps": string[], "expected": string}
  ]
}

Rules:
- JSON only. No markdown.
- Provide a concise but useful set of tests focused on the provided artifacts and architecture.
- Prefer small, deterministic tests.
"""


def _qa_context(requirements: str,
                arch: Optional[Union[ArchitectureSpec, dict]],
                dev: Optional[DevOutput]) -> str:
    arch_json = None
    if arch is not None:
        if isinstance(arch, ArchitectureSpec):
            arch_json = json.dumps(arch.model_dump(), ensure_ascii=False)
        elif isinstance(arch, dict):
            arch_json = json.dumps(arch, ensure_ascii=False)

    dev_summary = None
    dev_paths = []
    if dev is not None:
        try:
            dev_summary = dev.summary
            dev_paths = [a.path for a in dev.artifacts]
        except Exception:
            pass

    parts = [f"Requirements:\n{requirements.strip()}\n"]
    if arch_json:
        parts.append(f"ArchitectureSpec (JSON):\n{arch_json}\n")
    if dev_summary:
        parts.append(f"Dev Summary:\n{dev_summary}\n")
    if dev_paths:
        parts.append("Artifacts:\n" + "\n".join(dev_paths) + "\n")
    parts.append("Output contract: return JSON with keys: scope, test_cases[].")
    return "\n\n".join(parts)


async def generate_qa_plan(
    requirements: str,
    arch_spec: Optional[Union[ArchitectureSpec, dict]] = None,
    dev_output: Optional[DevOutput] = None,
) -> QATestPlan:
    model = settings.QA_MODEL
    user = _qa_context(requirements, arch_spec, dev_output)
    return await ollama.chat_json(
        model=model,
        system=QA_SYSTEM,
        user=user,
        schema=QATestPlan,
    )
