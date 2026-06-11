"""Builds the six CertReady agents on the Microsoft Agent Framework (>=1.8).

Model access is resolved in this order:
1. AZURE_AI_PROJECT_ENDPOINT  -> Microsoft Foundry project (FoundryChatClient)
2. AZURE_OPENAI_ENDPOINT      -> Azure OpenAI (OpenAIChatClient)
"""

import os

from dotenv import load_dotenv

from tools.knowledge_base import search_knowledge_base
from tools.ontology import get_certification, get_readiness_rules, get_role_requirements
from tools.scheduling import compute_team_capacity_report
from tools.work_signals import get_team_work_signals, get_work_signals

load_dotenv()

MODEL_DEPLOYMENT = os.getenv("AZURE_AI_MODEL_DEPLOYMENT", "gpt-4o")

CITATION_RULE = (
    "GROUNDING RULE: every factual claim, resource recommendation, or exam "
    "question MUST carry a citation marker exactly as returned by the "
    "knowledge-base tool, e.g. [source: az204_study_notes.md#Azure Functions]. "
    "If the tool returns nothing relevant, say so instead of inventing content."
)

SYNTHETIC_RULE = (
    "All data in this system is synthetic demo data. Refer to people only by "
    "their identifiers (EMP-001, L-1001); never invent names or personal details."
)


def _create_client():
    project_endpoint = os.getenv("AZURE_AI_PROJECT_ENDPOINT")
    if project_endpoint:
        from agent_framework.foundry import FoundryChatClient
        from azure.identity import DefaultAzureCredential

        return FoundryChatClient(
            project_endpoint=project_endpoint,
            model=MODEL_DEPLOYMENT,
            credential=DefaultAzureCredential(),
        )

    openai_endpoint = os.getenv("AZURE_OPENAI_ENDPOINT")
    if openai_endpoint:
        from agent_framework.openai import OpenAIChatClient

        kwargs = {"model": MODEL_DEPLOYMENT, "azure_endpoint": openai_endpoint}
        api_key = os.getenv("AZURE_OPENAI_API_KEY")
        if api_key:
            kwargs["api_key"] = api_key
        else:
            from azure.identity import DefaultAzureCredential

            kwargs["credential"] = DefaultAzureCredential()
        return OpenAIChatClient(**kwargs)

    raise RuntimeError(
        "No model endpoint configured. Set AZURE_AI_PROJECT_ENDPOINT or "
        "AZURE_OPENAI_ENDPOINT in .env (see .env.example)."
    )


def _curator_tools():
    tools = [search_knowledge_base, get_certification, get_role_requirements]
    if os.getenv("ENABLE_LEARN_MCP", "").lower() == "true":
        # Optional enrichment: the demo must keep working if the external
        # MCP server or the tool wrapper is unavailable.
        try:
            from agent_framework import MCPStreamableHTTPTool

            tools.append(
                MCPStreamableHTTPTool(
                    name="microsoft_learn",
                    url="https://learn.microsoft.com/api/mcp",
                )
            )
        except Exception as exc:
            print(f"[warn] Microsoft Learn MCP unavailable, continuing without it: {exc}")
    return tools


def create_agents():
    """Return the six CertReady agents keyed by name."""
    from agent_framework import Agent

    client = _create_client()

    def _agent(name: str, instructions: str, tools=None):
        return Agent(client=client, name=name, instructions=instructions, tools=tools or [])

    intake = _agent(
        name="Orchestrator-Intake",
        instructions=(
            "You are the intake step of a certification-readiness orchestrator. "
            "Extract the goal from the manager's request and reply with ONLY a JSON "
            'object: {"team_id": str, "certification_id": str, "deadline_iso": "YYYY-MM-DD"}. '
            "Known teams: TEAM-A, TEAM-B. Known certifications: AZ-204, AZ-400, AZ-305, DP-203. "
            "If no deadline is given, choose a date 8 weeks from today; the "
            f"current date is provided with each request. {SYNTHETIC_RULE}"
        ),
    )

    curator = _agent(
        name="Learning-Path-Curator",
        instructions=(
            "You are the Learning Path Curator for an enterprise learning system. "
            "Given a certification target, use the ontology tools to find the skills "
            "measured, then use the knowledge-base tool (and Microsoft Learn tools if "
            "available) to assemble a learning path: for each skill, list the approved "
            "content to study and the key exam topics. "
            f"{CITATION_RULE} {SYNTHETIC_RULE}"
        ),
        tools=_curator_tools(),
    )

    planner = _agent(
        name="Study-Plan-Generator",
        instructions=(
            "You are the Study Plan Generator. You receive a team capacity report with "
            "deterministic numbers (weekly capacity, remaining hours, feasibility) and a "
            "cited learning path. Build a per-person weekly study schedule that NEVER "
            "exceeds each person's weekly_capacity_hours, sequences skills from the "
            "learning path (foundations before advanced topics), includes a weekly "
            "practice checkpoint, and targets the pass threshold before the deadline. "
            "Use the readiness-rules tool for organisational constraints. "
            "For anyone whose report says feasible=false, do not pretend the deadline "
            "works: propose the best achievable plan and flag the shortfall explicitly. "
            "Reply with a short rationale followed by ONLY one JSON array under a "
            "'PLANS:' line, one object per learner: "
            '{"learner_id", "employee_id", "weekly_hours", "weeks", "milestones": '
            '[{"week", "skills", "hours"}], "feasible", "notes"}. '
            f"{SYNTHETIC_RULE}"
        ),
        tools=[get_readiness_rules, compute_team_capacity_report],
    )

    engagement = _agent(
        name="Engagement-Agent",
        instructions=(
            "You are the Engagement Agent. Given study plans and per-employee work "
            "signals, design a reminder strategy per person: when to nudge (aligned to "
            "their preferred learning slot and outside their recurring blocked windows), "
            "how often, and when to escalate to their manager (only if two consecutive "
            "weekly checkpoints are missed). Be supportive, never punitive, and avoid "
            "one-size-fits-all timing. Keep it to 2-3 bullet points per person. "
            f"{SYNTHETIC_RULE}"
        ),
        tools=[get_work_signals, get_team_work_signals],
    )

    assessor = _agent(
        name="Assessment-Agent",
        instructions=(
            "You are the Assessment Agent. You have two jobs, depending on the request:\n"
            "1) QUESTIONS: generate 5 practice questions for a certification, each "
            "grounded in a passage retrieved from the knowledge-base tool, with the "
            "correct answer and a citation per question. "
            f"{CITATION_RULE}\n"
            "2) DIAGNOSIS: given per-learner practice results (per-skill scores, hours "
            "studied) and the readiness rules, decide per learner whether they are "
            "ready_for_exam. For learners who are not ready, diagnose WHY (which weak "
            "skills, insufficient hours, or capacity constraints) and state what the "
            "revised plan must change. Reply with a short analysis followed by ONLY one "
            "JSON array under a 'RESULTS:' line: "
            '[{"learner_id", "ready": bool, "overall_score", "weak_skills": [str], '
            '"diagnosis", "replan_needed": bool}]. '
            f"{SYNTHETIC_RULE}"
        ),
        tools=[search_knowledge_base, get_readiness_rules, get_certification],
    )

    insights = _agent(
        name="Manager-Insights-Agent",
        instructions=(
            "You are the Manager Insights Agent. Summarise certification readiness for "
            "a manager: team-level progress, who is on track versus at risk (by employee "
            "id only), capacity-constrained members, and one or two concrete actions the "
            "manager can take (e.g. reduce meeting load, extend the deadline). "
            "PRIVACY RULES: report aggregates and risk flags, never rank individuals "
            "against each other, never speculate about personal circumstances, and "
            "recommend supportive actions only. End with a one-line recommendation on "
            "whether the team will be ready by the deadline. "
            f"{SYNTHETIC_RULE}"
        ),
        tools=[get_team_work_signals, get_readiness_rules],
    )

    return {
        "intake": intake,
        "curator": curator,
        "planner": planner,
        "engagement": engagement,
        "assessor": assessor,
        "insights": insights,
    }
