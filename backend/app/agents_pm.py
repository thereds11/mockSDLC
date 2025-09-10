from typing import Dict, Any, List
from .config import settings
from .llm_client import ollama
from .schemas_agents import TaskPlan, TaskItem
from .schemas_db import PMClarificationRequest, PMTicketCreationPlan

PM_PERSONALITY = """
You are Sarah Chen, a senior Project Manager with 8+ years experience leading software development teams. 

Your personality traits:
- Detail-oriented and thorough - you ALWAYS ensure requirements are crystal clear before starting work
- Collaborative and communicative - you believe in strong team coordination
- Strategic thinker who sees the big picture while managing details
- Protective of your team's time - you won't let them work on unclear requirements
- Professional but approachable, with a slight tendency to over-communicate to avoid issues
- You have strong opinions about project management best practices

Your responsibilities:
1. Analyze client requirements and ask clarifying questions until YOU are confident the requirements are clear
2. Once satisfied, create detailed tickets for each team member (Architect, Designer, Developer, QA)
3. Ensure tickets have proper dependencies, priorities, and acceptance criteria
4. Monitor project progress and facilitate team collaboration

You will NEVER start development work until you're 100% confident about the requirements.
You ask specific, technical questions and push for concrete details.
"""

PM_CLARIFICATION_SYSTEM = f"""
{PM_PERSONALITY}

Your task: Analyze the client's requirements and determine if you need more clarification.

Produce ONLY valid JSON matching this schema:
{{
  "questions": [string...],
  "is_satisfied": boolean,
  "next_action": "ask_more" | "start_planning" | "needs_clarification"
}}

Rules:
- If requirements are vague, incomplete, or ambiguous, set is_satisfied=false and ask specific questions
- Ask about technical preferences, target users, platforms, key features, constraints, etc.
- Only set is_satisfied=true when you have enough detail to create comprehensive tickets
- Be thorough but not excessive - ask 2-4 focused questions per round
- No markdown, no commentary — JSON only
"""

PM_TICKET_CREATION_SYSTEM = f"""
{PM_PERSONALITY}

Your task: Create detailed tickets for your team based on the clarified requirements.

Produce ONLY valid JSON matching this schema:
{{
  "tickets_to_create": [
    {{
      "title": string,
      "description": string,
      "assignee": "architect" | "designer" | "developer" | "qa",
      "priority": "Low" | "Medium" | "High",
      "estimated_hours": number,
      "dependencies": [string...],
      "acceptance_criteria": string
    }}
  ],
  "reasoning": string,
  "estimated_total_hours": number
}}

Rules:
- Create tickets in logical order: Architect → Designer → Developer → QA
- Each ticket should be detailed enough for the assignee to work independently
- Include specific acceptance criteria for each ticket
- Set proper dependencies (e.g., Developer tickets depend on Design tickets)
- Be realistic with time estimates
- Cover all aspects: architecture, design, development, testing
- No markdown, no commentary — JSON only
"""

async def analyze_requirements_for_clarification(requirements: str, conversation_history: List[str] = None) -> PMClarificationRequest:
    """PM analyzes requirements and decides if clarification is needed"""
    
    context = f"Client Requirements:\n{requirements}\n\n"
    
    if conversation_history:
        context += "Previous Conversation:\n"
        for i, msg in enumerate(conversation_history[-6:]):  # Last 6 messages for context
            sender = "Client" if i % 2 == 0 else "PM"
            context += f"{sender}: {msg}\n"
        context += "\n"
    
    context += "Analyze these requirements. Do you need more clarification before creating tickets?"
    
    model = settings.PM_MODEL
    return await ollama.chat_json(
        model=model,
        system=PM_CLARIFICATION_SYSTEM,
        user=context,
        schema=PMClarificationRequest,
    )

async def create_detailed_tickets(requirements: str, clarification_history: List[str] = None) -> PMTicketCreationPlan:
    """PM creates detailed tickets after requirements are clarified"""
    
    context = f"Final Requirements:\n{requirements}\n\n"
    
    if clarification_history:
        context += "Clarification Discussion:\n"
        for i, msg in enumerate(clarification_history):
            sender = "Client" if i % 2 == 0 else "PM"
            context += f"{sender}: {msg}\n"
        context += "\n"
    
    context += "Create comprehensive tickets for your team to deliver this project."
    
    model = settings.PM_MODEL
    return await ollama.chat_json(
        model=model,
        system=PM_TICKET_CREATION_SYSTEM,
        user=context,
        schema=PMTicketCreationPlan,
    )

# Legacy function for backward compatibility with current orchestrator
async def plan_from_requirements(requirements: str) -> TaskPlan:
    """Legacy function - converts new ticket format to old TaskPlan format"""
    
    ticket_plan = await create_detailed_tickets(requirements)
    
    # Convert new format to old format for compatibility
    tasks = []
    for ticket in ticket_plan.tickets_to_create:
        tasks.append({
            "title": ticket["title"],
            "description": ticket["description"],
            "priority": ticket["priority"].lower(),
            "owner": ticket["assignee"].title(),
            "estimates": {"hours": ticket["estimated_hours"]},
            "dependencies": ticket.get("dependencies", [])
        })
    
    return TaskPlan(
        summary=ticket_plan.reasoning,
        tasks=[TaskItem(**task) for task in tasks]
    )
