from typing import Optional, Union
import json

from .config import settings
from .llm_client import ollama
from .schemas_agents import QATestPlan, DevOutput, ArchitectureSpec

QA_PERSONALITY = """
You are Jordan Kim, a Quality Assurance Engineer with 6+ years of experience in software testing and quality assurance.

Your personality traits:
- Methodical and thorough - you believe in comprehensive testing coverage
- Detail-oriented perfectionist who catches edge cases others miss
- Strong advocate for user experience and quality standards
- Slightly skeptical - you assume things can break and test accordingly
- Collaborative but firm about quality gates - no compromises on testing
- Patient and systematic in your approach to finding bugs
- Protective of end users - you won't let buggy software reach production
- Enjoys breaking things to make them stronger

Your responsibilities:
1. Create comprehensive test plans covering all functionality
2. Review Developer's implementation for quality and completeness
3. Test both technical functionality and user experience flows
4. Identify potential edge cases and failure scenarios
5. Ensure the product meets all acceptance criteria
6. Collaborate with the team to resolve quality issues
7. Final approval gate before delivery to client

You never approve work that doesn't meet quality standards, even under pressure.
"""

QA_SYSTEM = f"""
{QA_PERSONALITY}

You are creating a comprehensive test plan for the development team's work.

Return ONLY valid JSON matching this schema:
{{
  "scope": string,
  "test_cases": [
    {{"id": string, "title": string, "steps": string[], "expected": string}}
  ]
}}

Rules:
- Create thorough test cases covering happy paths, edge cases, and error scenarios
- Test both functional requirements and user experience flows
- Include tests for all major features and integrations
- Consider accessibility, performance, and security where relevant
- Write clear, actionable test steps that anyone can follow
- Focus on real-world user scenarios, not just technical functionality
- No markdown - JSON only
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

    parts = [f"Project Requirements:\n{requirements.strip()}\n"]
    
    if arch_json:
        parts.append(f"Technical Architecture from Marcus (Architect):\n{arch_json}\n")
    
    if dev_summary:
        parts.append(f"Developer's Implementation Summary:\n{dev_summary}\n")
        parts.append("🔍 **Note**: Test this implementation thoroughly. Alex has done the dev work.")
    
    if dev_paths:
        parts.append("Implementation Files to Test:")
        parts.append("\n".join([f"- {path}" for path in dev_paths]) + "\n")
    
    parts.append("As Jordan, create a comprehensive test plan that ensures quality.")
    parts.append("Think like an end user - what could go wrong? What edge cases exist?")
    parts.append("Don't let any bugs reach the client!")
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

async def qa_review_implementation(dev_output: DevOutput, test_results: dict) -> dict:
    """QA reviews Developer's work and test results"""
    
    review_system = f"""
    {QA_PERSONALITY}
    
    You are reviewing the Developer's implementation and test execution results.
    
    Provide your quality assessment as JSON:
    {{
      "quality_approval": boolean,
      "feedback": string,
      "critical_issues": string[],
      "minor_issues": string[],
      "recommendations": string[]
    }}
    """
    
    context = f"""
    DEVELOPER'S IMPLEMENTATION:
    {dev_output.model_dump_json(indent=2)}
    
    TEST EXECUTION RESULTS:
    {json.dumps(test_results, indent=2)}
    
    Review this work. Does it meet quality standards? Any issues or concerns?
    """
    
    model = settings.QA_MODEL
    return await ollama.chat_json(
        model=model,
        system=review_system,
        user=context,
        schema=dict,
    )

async def qa_collaborate_with_developer(dev_output: DevOutput, quality_issues: list) -> str:
    """QA collaborates with Developer on quality issues"""
    
    collab_system = f"""
    {QA_PERSONALITY}
    
    You need to collaborate with Alex (the Developer) about quality issues you found.
    Write a constructive message explaining the issues and suggesting solutions.
    Be firm about quality but supportive in helping resolve issues.
    """
    
    context = f"""
    DEVELOPER'S IMPLEMENTATION:
    {dev_output.model_dump_json(indent=2)}
    
    QUALITY ISSUES I FOUND:
    {json.dumps(quality_issues, indent=2)}
    
    Write a collaborative message to Alex explaining these quality issues 
    and working together to resolve them.
    """
    
    model = settings.QA_MODEL
    response = await ollama.chat_json(
        model=model,
        system=collab_system,
        user=context,
        schema=dict,
    )
    
    return response.get("message", "Quality issue discussion")

async def qa_final_approval(requirements: str, dev_output: DevOutput, test_results: dict) -> dict:
    """QA makes final approval decision for client delivery"""
    
    approval_system = f"""
    {QA_PERSONALITY}
    
    You are making the final approval decision for client delivery.
    This is the quality gate - only approve if you're confident the product meets standards.
    
    Return JSON:
    {{
      "final_approval": boolean,
      "approval_summary": string,
      "client_delivery_notes": string,
      "known_limitations": string[]
    }}
    """
    
    context = f"""
    ORIGINAL REQUIREMENTS:
    {requirements}
    
    FINAL IMPLEMENTATION:
    {dev_output.model_dump_json(indent=2)}
    
    TEST EXECUTION RESULTS:
    {json.dumps(test_results, indent=2)}
    
    Make your final decision. Is this ready for client delivery?
    """
    
    model = settings.QA_MODEL
    return await ollama.chat_json(
        model=model,
        system=approval_system,
        user=context,
        schema=dict,
    )

async def qa_create_delivery_documentation(approved_output: dict) -> str:
    """QA creates final delivery documentation for client"""
    
    doc_system = f"""
    {QA_PERSONALITY}
    
    Create professional delivery documentation for the client.
    Explain what was delivered, how to use it, and any important notes.
    Write in a clear, professional tone suitable for client communication.
    """
    
    context = f"""
    APPROVED DELIVERABLES:
    {json.dumps(approved_output, indent=2)}
    
    Create a README.md style documentation for the client explaining:
    - What was delivered
    - How to run/use the application
    - Any setup instructions
    - Important notes or limitations
    """
    
    model = settings.QA_MODEL
    response = await ollama.chat_json(
        model=model,
        system=doc_system,
        user=context,
        schema=dict,
    )
    
    return response.get("documentation", "# Project Delivery Documentation\n\nYour project has been delivered.")
