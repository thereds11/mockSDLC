from typing import Dict, Any
from .config import settings
from .llm_client import ollama
from .schemas_agents import TaskPlan

PM_SYSTEM = """
You are the PM agent. Produce ONLY valid JSON matching this exact schema:

{
  "summary": string,
  "tasks": [
    {
      "title": string,
      "description": string,
      "priority": "low" | "medium" | "high",
      "owner": "PM" | "Architect" | "Developer" | "Designer" | "QA",
      "estimates": { "hours": number },
      "dependencies": string[]
    }
  ]
}

Rules:
- Keys and enum values must match exactly (lowercase for priority).
- Do NOT include fields like id, projectName, estimatedHours (outside estimates.hours), etc.
- No markdown, no commentary — JSON only.
"""

async def plan_from_requirements(requirements: str) -> TaskPlan:
    model = settings.PM_MODEL
    return await ollama.chat_json(
        model=model,
        system=PM_SYSTEM,
        user=requirements,
        schema=TaskPlan,
    )
