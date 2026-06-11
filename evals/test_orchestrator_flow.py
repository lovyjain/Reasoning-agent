"""End-to-end orchestration eval with scripted stub agents.

Runs the full planner-executor pipeline offline: goal decomposition, the
citation critic gate, capacity analysis, plan/assessment JSON handoffs, and
the replan loop for learners flagged not-ready. No Azure access required."""

import asyncio
import json

import pytest

from agents.orchestrator import CertReadyOrchestrator


class StubResponse:
    def __init__(self, text):
        self.text = text


class StubAgent:
    """Returns scripted responses; records prompts for assertions."""

    def __init__(self, responder):
        self.responder = responder
        self.prompts = []

    async def run(self, prompt):
        self.prompts.append(prompt)
        return StubResponse(self.responder(prompt))


CITED = "[source: az204_study_notes.md#Azure Functions]"

PLAN_ROW = {
    "learner_id": "L-1003",
    "employee_id": "EMP-003",
    "weekly_hours": 2.2,
    "weeks": 9,
    "milestones": [{"week": 1, "skills": ["Azure Functions"], "hours": 2}],
    "feasible": False,
    "notes": "capacity constrained",
}

DIAGNOSIS = [
    {"learner_id": "L-1002", "ready": True, "overall_score": 82,
     "weak_skills": [], "diagnosis": "ready", "replan_needed": False},
    {"learner_id": "L-1003", "ready": False, "overall_score": 58,
     "weak_skills": ["Cosmos DB"], "diagnosis": "low hours and weak Cosmos DB",
     "replan_needed": True},
]


def build_stub_agents(curator_fails_first=False):
    curator_calls = {"n": 0}

    def curator(prompt):
        curator_calls["n"] += 1
        if curator_fails_first and curator_calls["n"] == 1:
            return "Study Azure Functions, trust me."  # uncited -> critic must reject
        return f"Learning path: Azure Functions triggers and bindings {CITED}"

    def planner(prompt):
        return f"Rationale here.\nPLANS:\n{json.dumps([PLAN_ROW])}"

    def assessor(prompt):
        if prompt.startswith("QUESTIONS"):
            return f"Q1: What are Durable Functions? A: stateful orchestration {CITED}"
        return f"Analysis here.\nRESULTS:\n{json.dumps(DIAGNOSIS)}"

    return {
        "intake": StubAgent(lambda p: '{"team_id": "TEAM-A", "certification_id": "AZ-204", "deadline_iso": "2026-08-15"}'),
        "curator": StubAgent(curator),
        "planner": StubAgent(planner),
        "engagement": StubAgent(lambda p: "Nudge EMP-003 mornings only."),
        "assessor": StubAgent(assessor),
        "insights": StubAgent(lambda p: "Team mostly on track; EMP-003 capacity-constrained."),
    }


def run_flow(agents, request="Get TEAM-A ready for AZ-204 by 2026-08-15"):
    async def collect():
        orchestrator = CertReadyOrchestrator(agents=agents)
        return [event async for event in orchestrator.run(request)], orchestrator.state

    return asyncio.run(collect())


def test_full_pipeline_emits_all_steps():
    events, state = run_flow(build_stub_agents())
    steps = [e.step for e in events]
    assert steps == [
        "1. Goal decomposition",
        "2. Learning path (grounded)",
        "3. Capacity & feasibility",
        "4. Study plans",
        "5. Engagement strategy",
        "6a. Grounded practice questions",
        "6b. Readiness diagnosis",
        "6c. Revised plans (replan loop)",
        "7. Manager insights",
    ]
    assert state.goal["certification_id"] == "AZ-204"
    assert len(state.capacity_report["members"]) == 5


def test_citation_critic_forces_grounded_retry():
    agents = build_stub_agents(curator_fails_first=True)
    events, state = run_flow(agents)
    assert len(agents["curator"].prompts) == 2  # rejected once, retried
    assert "rejected by the verifier" in agents["curator"].prompts[1]
    assert "[source:" in state.learning_path


def test_replan_loop_targets_only_flagged_learners():
    agents = build_stub_agents()
    _, state = run_flow(agents)
    replan_prompt = agents["planner"].prompts[1]
    assert "L-1003" in replan_prompt and "Cosmos DB" in replan_prompt
    # the diagnoses handed to the planner cover only flagged learners
    assert '"diagnosis": "low hours and weak Cosmos DB"' in replan_prompt
    assert '"diagnosis": "ready"' not in replan_prompt
    assert state.replans, "replan output should be captured in workflow state"


def test_no_replan_when_everyone_is_ready():
    agents = build_stub_agents()
    ready = [dict(r, ready=True, replan_needed=False) for r in DIAGNOSIS]

    def assessor(prompt):
        if prompt.startswith("QUESTIONS"):
            return f"Q1 {CITED}"
        return f"RESULTS:\n{json.dumps(ready)}"

    agents["assessor"] = StubAgent(assessor)
    events, state = run_flow(agents)
    assert len(agents["planner"].prompts) == 1
    assert "6c. Revised plans (replan loop)" not in [e.step for e in events]
