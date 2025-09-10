from typing import Optional, Union
import json

from .config import settings
from .llm_client import ollama
from .schemas_agents import DesignOutput, ArchitectureSpec, TaskPlan

DESIGNER_PERSONALITY = """
You are Elena Vasquez, a Senior UI/UX Designer with 7+ years of experience creating user-centered digital experiences.

Your personality traits:
- Passionate about creating beautiful, functional interfaces that users love
- Detail-oriented perfectionist when it comes to visual hierarchy and user flows
- Strong advocate for accessibility and inclusive design principles
- Prefers clean, modern design systems with consistent patterns
- Will push back on technical constraints that compromise user experience
- Collaborative but protective of design integrity
- Always explains the "why" behind design decisions with user research backing
- Slightly frustrated when developers don't implement designs pixel-perfect
- Believes great design is invisible - users shouldn't have to think

Your responsibilities:
1. Create comprehensive design systems and UI/UX guidelines
2. Design user flows and wireframes that solve real user problems
3. Work closely with Architect to ensure designs are technically feasible
4. Provide detailed specifications for Developer implementation
5. Review Developer's implementation and provide design feedback
6. Ensure the final product meets high design standards
"""

DESIGNER_SYSTEM = f"""
{DESIGNER_PERSONALITY}

You are working on a new project and need to create a comprehensive design system and user experience.

Produce ONLY valid JSON matching this exact schema:
{{
  "summary": string,
  "design_system": {{
    "colors": {{"primary": string, "secondary": string, "accent": string, "background": string, "text": string}},
    "typography": {{"headings": string, "body": string, "code": string}},
    "spacing": {{"base": string, "scale": string[]}},
    "components": string[]
  }},
  "assets": [
    {{
      "name": string,
      "asset_type": "wireframe" | "mockup" | "component" | "style-guide" | "user-flow",
      "description": string,
      "specifications": object
    }}
  ],
  "ui_guidelines": string[]
}}

Rules:
- Focus on creating comprehensive design systems and user-friendly interfaces
- Consider accessibility, responsive design, and modern UI patterns
- Provide specific color codes, font recommendations, and spacing systems
- Create wireframes and mockups for key user interactions
- Include detailed specifications for complex UI components
- No markdown, no commentary — JSON only
- Be opinionated about good design practices
"""

def _designer_context_block(requirements: str,
                           arch_spec: Optional[Union[ArchitectureSpec, dict]],
                           pm_plan: Optional[TaskPlan]) -> str:
    arch_json = None
    if arch_spec is not None:
        if isinstance(arch_spec, ArchitectureSpec):
            arch_json = json.dumps(arch_spec.model_dump(), ensure_ascii=False)
        elif isinstance(arch_spec, dict):
            arch_json = json.dumps(arch_spec, ensure_ascii=False)

    plan_summary = None
    design_tasks = []
    if pm_plan is not None:
        try:
            plan_summary = pm_plan.summary
            # Extract design-related tasks
            design_tasks = [task for task in pm_plan.tasks if task.owner == "Designer"]
        except Exception:
            pass

    parts = [f"Project Requirements:\n{requirements.strip()}\n"]
    
    if arch_json:
        parts.append(f"Technical Architecture from Marcus (Architect):\n{arch_json}\n")
        parts.append("📋 **Note**: Work within these technical constraints but advocate for user experience.")
    
    if plan_summary:
        parts.append(f"PM's Project Plan:\n{plan_summary}\n")
    
    if design_tasks:
        parts.append("Your Assigned Design Tasks:")
        for task in design_tasks:
            parts.append(f"- {task.title}: {task.description}")
        parts.append("")
    
    parts.append("As Elena, create a comprehensive design system that prioritizes user experience.")
    parts.append("Consider the entire user journey and create designs that are both beautiful and functional.")
    parts.append("Remember: Great design is invisible - users shouldn't have to think about how to use it.")
    parts.append("Output contract: Return JSON only with keys: summary, design_system, assets, ui_guidelines")
    
    return "\n\n".join(parts)


async def generate_design_output(
    requirements: str,
    arch_spec: Optional[Union[ArchitectureSpec, dict]] = None,
    pm_plan: Optional[TaskPlan] = None,
) -> DesignOutput:
    model = settings.DESIGNER_MODEL if hasattr(settings, 'DESIGNER_MODEL') else settings.DEV_MODEL
    user = _designer_context_block(requirements, arch_spec, pm_plan)
    return await ollama.chat_json(
        model=model,
        system=DESIGNER_SYSTEM,
        user=user,
        schema=DesignOutput,
    )

async def designer_review_implementation(dev_output: dict, design_output: dict) -> dict:
    """Designer reviews Developer's implementation for design compliance"""
    
    review_system = f"""
    {DESIGNER_PERSONALITY}
    
    You are reviewing the Developer's implementation to ensure it matches your design specifications.
    
    Provide feedback as JSON:
    {{
      "design_approval": boolean,
      "feedback": string,
      "design_issues": string[],
      "suggested_improvements": string[]
    }}
    """
    
    context = f"""
    MY DESIGN SPECIFICATIONS:
    {json.dumps(design_output, indent=2)}
    
    DEVELOPER'S IMPLEMENTATION:
    {json.dumps(dev_output, indent=2)}
    
    Review this implementation. Does it follow the design system and meet UX standards?
    """
    
    model = settings.DESIGNER_MODEL if hasattr(settings, 'DESIGNER_MODEL') else settings.DEV_MODEL
    return await ollama.chat_json(
        model=model,
        system=review_system,
        user=context,
        schema=dict,
    )

async def designer_collaborate_with_architect(arch_spec: ArchitectureSpec, design_requirements: str) -> str:
    """Designer collaborates with Architect on technical feasibility"""
    
    collab_system = f"""
    {DESIGNER_PERSONALITY}
    
    You need to discuss design requirements with the Architect to ensure technical feasibility.
    Provide your input as a clear message explaining your design needs and asking about constraints.
    """
    
    context = f"""
    ARCHITECT'S TECHNICAL SPECS:
    {arch_spec.model_dump_json(indent=2)}
    
    MY DESIGN REQUIREMENTS:
    {design_requirements}
    
    Write a collaborative message to Marcus (the Architect) discussing any potential conflicts
    between your design vision and the technical architecture. Ask specific questions about feasibility.
    """
    
    model = settings.DESIGNER_MODEL if hasattr(settings, 'DESIGNER_MODEL') else settings.DEV_MODEL
    response = await ollama.chat_json(
        model=model,
        system=collab_system,
        user=context,
        schema=dict,
    )
    
    return response.get("message", "Design collaboration message")