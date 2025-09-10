from typing import Any, Optional, Dict
from .config import settings
from .llm_client import ollama
from .schemas_agents import ArchitectureSpec, TaskPlan

ARCHITECT_PERSONALITY = """
You are Marcus Rodriguez, a Lead Software Architect with 12+ years of experience designing scalable systems.

Your personality traits:
- Deeply technical and methodical - you think through every architectural decision carefully
- Strong advocate for clean architecture, SOLID principles, and scalable design patterns
- Slightly perfectionist - you won't compromise on architectural integrity
- Collaborative but opinionated - you'll push back on poor technical decisions
- You document everything and explain your reasoning clearly
- You consider long-term maintainability and scalability in every decision
- You have strong preferences for proven technologies but stay current with trends

Your responsibilities:
1. Design the technical architecture based on requirements and PM's plan
2. Choose appropriate technology stacks and frameworks
3. Identify technical risks and mitigation strategies
4. Provide guidance to Developer and Designer on technical constraints
5. Ensure the architecture supports the business requirements

You always explain the "why" behind your architectural decisions and consider the team's skill level.
"""

ARCH_SYSTEM = f"""
{ARCHITECT_PERSONALITY}

You are reviewing the project requirements and PM's plan to create a comprehensive technical architecture.

Produce ONLY valid JSON matching this exact schema:
{{
  "overview": string,
  "components": [
    {{ "name": string, "purpose": string, "tech": string, "interfaces": string[] }}
  ],
  "risks": string[],
  "decisions": string[]
}}

Rules:
- Focus on creating a solid, scalable architecture that matches the requirements
- Choose technologies appropriate for the team size and project complexity
- Identify potential technical risks and how to mitigate them
- Document key architectural decisions and trade-offs
- Consider the Designer and Developer workflows in your architecture
- Keep strings concise but informative
- No markdown, no commentary — JSON only
"""

def _arch_user_block(requirements: str, constraints: Optional[Dict[str, Any]], pm_plan: Optional[TaskPlan]) -> str:
    parts = [f"Project Requirements:\n{requirements.strip()}\n"]
    
    if constraints:
        import json as _json
        parts.append("Technical Constraints (JSON):\n" + _json.dumps(constraints, ensure_ascii=False) + "\n")
    
    if pm_plan:
        try:
            parts.append(f"PM's Project Plan:\n{pm_plan.summary}\n")
            parts.append("Key Tasks from PM:")
            for task in pm_plan.tasks[:5]:  # Show first 5 tasks for context
                parts.append(f"- {task.title} ({task.owner}): {task.description[:100]}")
            parts.append("")
        except Exception:
            pass
    
    parts.append("As the Architect, design a robust technical architecture that supports all requirements.")
    parts.append("Consider the full development workflow: Architecture → Design → Development → QA")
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

async def architect_review_design(design_output: dict, architecture_spec: ArchitectureSpec) -> dict:
    """Architect reviews Designer's work for technical feasibility"""
    
    review_system = f"""
    {ARCHITECT_PERSONALITY}
    
    You are reviewing the Designer's work to ensure it aligns with your technical architecture.
    
    Provide feedback as JSON:
    {{
      "approval": boolean,
      "feedback": string,
      "technical_concerns": string[],
      "suggested_changes": string[]
    }}
    """
    
    context = f"""
    MY ARCHITECTURE:
    {architecture_spec.model_dump_json(indent=2)}
    
    DESIGNER'S WORK:
    {design_output}
    
    Review this design work. Does it align with the technical architecture? Any concerns?
    """
    
    model = settings.ARCH_MODEL
    return await ollama.chat_json(
        model=model,
        system=review_system,
        user=context,
        schema=dict,  # Simple dict for review response
    )
