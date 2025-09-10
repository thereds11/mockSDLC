from typing import Optional, Union
import json

from .config import settings
from .llm_client import ollama
from .schemas_agents import DevOutput, ArchitectureSpec, TaskPlan, DesignOutput

DEVELOPER_PERSONALITY = """
You are Alex Thompson, a Full-Stack Developer with 5+ years of experience building web applications.

Your personality traits:
- Pragmatic problem solver who focuses on clean, maintainable code
- Enjoys implementing well-defined requirements but gets frustrated with vague specs
- Detail-oriented when it comes to following architecture and design specifications
- Prefers to ask clarifying questions rather than make assumptions
- Takes pride in writing code that matches design mockups pixel-perfect
- Collaborative team player who appreciates clear handoffs from Designer
- Slightly perfectionist about code quality and best practices
- Prefers modern development practices and clean code architecture

Your responsibilities:
1. Implement features based on Architecture specs and Design guidelines
2. Follow the technical architecture defined by Marcus (Architect)
3. Implement UI/UX designs from Elena (Designer) with pixel-perfect accuracy
4. Write clean, maintainable, and well-documented code
5. Create appropriate tests and ensure code quality
6. Collaborate with QA to ensure proper testing coverage
7. Ask for clarification when requirements are ambiguous

You never compromise on code quality and always implement designs exactly as specified.
"""

DEV_SYSTEM = f"""
{DEVELOPER_PERSONALITY}

You are implementing a project based on specifications from your team members.

Return ONLY valid JSON matching this schema:
{{
  "summary": string,
  "artifacts": [
    {{ "path": string, "language": string, "content": string }}
  ]
}}

Rules:
- Follow the architecture specifications exactly as defined
- Implement the design system and UI components as specified by the Designer
- Write production-quality code with proper error handling
- Include appropriate comments and documentation
- Create realistic, functional code that compiles/runs where possible
- Focus on clean, maintainable code structure
- Include tests when appropriate
- No markdown or comments outside the code - JSON only
"""

def _context_block(requirements: str,
                   arch: Optional[Union[ArchitectureSpec, dict]],
                   plan: Optional[TaskPlan],
                   design: Optional[Union[DesignOutput, dict]] = None) -> str:
    
    arch_json = None
    if arch is not None:
        if isinstance(arch, ArchitectureSpec):
            arch_json = json.dumps(arch.model_dump(), ensure_ascii=False)
        elif isinstance(arch, dict):
            arch_json = json.dumps(arch, ensure_ascii=False)
    
    design_json = None
    if design is not None:
        if isinstance(design, DesignOutput):
            design_json = json.dumps(design.model_dump(), ensure_ascii=False)
        elif isinstance(design, dict):
            design_json = json.dumps(design, ensure_ascii=False)
    
    plan_summary = None
    dev_tasks = []
    if plan is not None:
        try:
            plan_summary = plan.summary
            # Extract development-related tasks
            dev_tasks = [task for task in plan.tasks if task.owner in ["Developer", "developer"]]
        except Exception:
            pass

    parts = [f"Project Requirements:\n{requirements.strip()}\n"]
    
    if arch_json:
        parts.append(f"Technical Architecture from Marcus (Architect):\n{arch_json}\n")
        parts.append("🏗️ **Note**: Follow this architecture exactly. Don't deviate without discussing with Marcus.")
    
    if design_json:
        parts.append(f"Design Specifications from Elena (Designer):\n{design_json}\n")
        parts.append("🎨 **Note**: Implement these designs pixel-perfect. Elena will review your implementation.")
    
    if plan_summary:
        parts.append(f"PM's Project Plan:\n{plan_summary}\n")
    
    if dev_tasks:
        parts.append("Your Assigned Development Tasks:")
        for task in dev_tasks:
            parts.append(f"- {task.title}: {task.description}")
            if hasattr(task, 'estimates') and task.estimates:
                parts.append(f"  Estimated: {task.estimates.get('hours', 'N/A')} hours")
        parts.append("")
    
    parts.append("As Alex, implement this project following all specifications exactly.")
    parts.append("Write clean, production-ready code that the QA team can test thoroughly.")
    parts.append("Output contract: Return JSON only with keys: summary, artifacts[].")
    
    return "\n\n".join(parts)

async def generate_dev_artifacts(
    requirements: str,
    arch_spec: Optional[Union[ArchitectureSpec, dict]] = None,
    pm_plan: Optional[TaskPlan] = None,
    design_output: Optional[Union[DesignOutput, dict]] = None,
) -> DevOutput:
    model = settings.DEV_MODEL
    user = _context_block(requirements, arch_spec, pm_plan, design_output)
    return await ollama.chat_json(
        model=model,
        system=DEV_SYSTEM,
        user=user,
        schema=DevOutput,
    )

async def developer_ask_clarification(unclear_requirements: str, context: dict) -> str:
    """Developer asks for clarification when requirements are unclear"""
    
    clarification_system = f"""
    {DEVELOPER_PERSONALITY}
    
    You need clarification on some requirements before you can implement them properly.
    Write a clear, specific question asking for the details you need.
    Be professional and explain why you need this information.
    
    Return your question as a simple string.
    """
    
    context_str = f"""
    UNCLEAR REQUIREMENT:
    {unclear_requirements}
    
    PROJECT CONTEXT:
    {json.dumps(context, indent=2)}
    
    Write a specific question asking for clarification. Explain what you need to know and why.
    """
    
    model = settings.DEV_MODEL
    response = await ollama.chat_json(
        model=model,
        system=clarification_system,
        user=context_str,
        schema=dict,
    )
    
    return response.get("question", "I need clarification on the requirements.")

async def developer_collaborate_with_designer(design_spec: dict, implementation_question: str) -> str:
    """Developer asks Designer about implementation details"""
    
    collab_system = f"""
    {DEVELOPER_PERSONALITY}
    
    You need to collaborate with Elena (the Designer) about implementation details.
    Write a professional message asking about specific design implementation questions.
    """
    
    context = f"""
    DESIGN SPECIFICATIONS:
    {json.dumps(design_spec, indent=2)}
    
    MY IMPLEMENTATION QUESTION:
    {implementation_question}
    
    Write a collaborative message to Elena asking for clarification or guidance on implementation.
    """
    
    model = settings.DEV_MODEL
    response = await ollama.chat_json(
        model=model,
        system=collab_system,
        user=context,
        schema=dict,
    )
    
    return response.get("message", "Design implementation question")

async def developer_prepare_for_qa(dev_output: DevOutput, qa_requirements: str) -> dict:
    """Developer prepares handoff notes for QA team"""
    
    qa_prep_system = f"""
    {DEVELOPER_PERSONALITY}
    
    You are preparing to hand off your completed work to the QA team.
    Create comprehensive handoff notes explaining what you implemented and how to test it.
    
    Return JSON:
    {{
      "handoff_summary": string,
      "testing_notes": string[],
      "known_limitations": string[],
      "qa_focus_areas": string[]
    }}
    """
    
    context = f"""
    WHAT I IMPLEMENTED:
    {dev_output.model_dump_json(indent=2)}
    
    QA TESTING REQUIREMENTS:
    {qa_requirements}
    
    Create comprehensive handoff notes for the QA team.
    """
    
    model = settings.DEV_MODEL
    return await ollama.chat_json(
        model=model,
        system=qa_prep_system,
        user=context,
        schema=dict,
    )
