"""CertReady orchestrator: planner-executor pipeline over the five agents.

The orchestrator owns workflow state and routing; the agents own reasoning.
Flow: intake -> curator (with citation critic) -> capacity report (deterministic)
-> planner -> engagement -> assessment loop (diagnose, replan once for anyone
not ready) -> manager insights.

Each step is yielded as an Event so a UI (CLI or Streamlit) can stream the
collaboration as it happens.
"""

import json
import re
from dataclasses import dataclass, field
from typing import AsyncIterator

from tools.assessment_sim import simulate_team_practice_results
from tools.jsonutil import extract_json
from tools.scheduling import compute_team_capacity_report

CITATION_PATTERN = re.compile(r"\[source: [^\]]+\]")
MAX_REPLAN_ROUNDS = 1


@dataclass
class Event:
    step: str
    agent: str
    content: str
    data: dict | list | None = None


@dataclass
class WorkflowState:
    goal: dict = field(default_factory=dict)
    learning_path: str = ""
    capacity_report: dict = field(default_factory=dict)
    plans: list = field(default_factory=list)
    engagement: str = ""
    questions: str = ""
    assessment: list = field(default_factory=list)
    replans: list = field(default_factory=list)
    insights: str = ""


def verify_citations(text: str) -> tuple[bool, str]:
    """Critic step: grounded outputs must carry knowledge-base citations."""
    count = len(CITATION_PATTERN.findall(text))
    if count == 0:
        return False, "Rejected: no [source: ...] citations found."
    return True, f"Verified: {count} citation(s) present."


def _section_after(text: str, marker: str) -> str:
    idx = text.find(marker)
    return text[idx + len(marker):] if idx != -1 else text


class CertReadyOrchestrator:
    def __init__(self, agents: dict | None = None):
        if agents is None:
            from agents.factory import create_agents

            agents = create_agents()
        self.agents = agents
        self.state = WorkflowState()

    async def _run_agent(self, key: str, prompt: str) -> str:
        response = await self.agents[key].run(prompt)
        return response.text

    async def run(self, request: str) -> AsyncIterator[Event]:
        state = self.state

        # 1. Intake: decompose the manager's goal into structured targets.
        raw = await self._run_agent("intake", request)
        state.goal = extract_json(raw)
        yield Event(
            "1. Goal decomposition", "Orchestrator-Intake",
            f"Target: **{state.goal['certification_id']}** for **{state.goal['team_id']}** "
            f"by **{state.goal['deadline_iso']}**",
            state.goal,
        )

        # 2. Curator: grounded learning path, with a citation critic gate.
        curator_prompt = (
            f"Build a learning path for certification {state.goal['certification_id']}."
        )
        for attempt in range(2):
            state.learning_path = await self._run_agent("curator", curator_prompt)
            ok, verdict = verify_citations(state.learning_path)
            if ok:
                break
            curator_prompt += (
                " Your previous answer was rejected by the verifier because it had no "
                "citations. Use the knowledge-base tool and cite every recommendation."
            )
        yield Event(
            "2. Learning path (grounded)", "Learning-Path-Curator",
            state.learning_path + f"\n\n> Citation critic: {verdict}",
        )

        # 3. Deterministic capacity report (Work IQ + Fabric IQ signals).
        report_json = compute_team_capacity_report(
            state.goal["certification_id"], state.goal["team_id"], state.goal["deadline_iso"]
        )
        state.capacity_report = json.loads(report_json)
        if "error" in state.capacity_report:
            yield Event("3. Capacity report", "Scheduler-Tool", state.capacity_report["error"])
            return
        at_risk = [m["employee_id"] for m in state.capacity_report["members"] if not m["feasible"]]
        yield Event(
            "3. Capacity & feasibility", "Scheduler-Tool (Work IQ + Fabric IQ signals)",
            f"{len(state.capacity_report['members'])} team members analysed. "
            + (f"Deadline at risk for: {', '.join(at_risk)}" if at_risk else "Deadline feasible for everyone."),
            state.capacity_report,
        )

        # 4. Planner: capacity-aware study plans.
        planner_prompt = (
            f"Team capacity report:\n{report_json}\n\n"
            f"Cited learning path:\n{state.learning_path}\n\n"
            "Build the per-person study plans."
        )
        planner_raw = await self._run_agent("planner", planner_prompt)
        state.plans = extract_json(_section_after(planner_raw, "PLANS:"))
        yield Event("4. Study plans", "Study-Plan-Generator", planner_raw, state.plans)

        # 5. Engagement strategy aligned to work rhythms.
        employee_ids = ",".join(m["employee_id"] for m in state.capacity_report["members"])
        state.engagement = await self._run_agent(
            "engagement",
            f"Study plans:\n{json.dumps(state.plans)}\n\nEmployees: {employee_ids}. "
            "Design the reminder strategy.",
        )
        yield Event("5. Engagement strategy", "Engagement-Agent", state.engagement)

        # 6. Assessment loop: grounded questions, simulated results, diagnosis,
        #    and one replanning round for anyone not ready.
        state.questions = await self._run_agent(
            "assessor",
            f"QUESTIONS: generate the practice questions for {state.goal['certification_id']}.",
        )
        ok, verdict = verify_citations(state.questions)
        yield Event(
            "6a. Grounded practice questions", "Assessment-Agent",
            state.questions + f"\n\n> Citation critic: {verdict}",
        )

        results_json = simulate_team_practice_results(
            state.goal["team_id"], state.goal["certification_id"]
        )
        diagnosis_raw = await self._run_agent(
            "assessor",
            f"DIAGNOSIS: here are the team practice results:\n{results_json}\n\n"
            f"Capacity context:\n{report_json}\n\nAssess readiness per learner.",
        )
        state.assessment = extract_json(_section_after(diagnosis_raw, "RESULTS:"))
        yield Event("6b. Readiness diagnosis", "Assessment-Agent", diagnosis_raw, state.assessment)

        # Replan for learners flagged by the assessor (self-correction loop).
        for _ in range(MAX_REPLAN_ROUNDS):
            flagged = [r for r in state.assessment if r.get("replan_needed")]
            if not flagged:
                break
            replan_prompt = (
                f"Team capacity report:\n{report_json}\n\n"
                f"Assessment diagnoses for learners who are NOT ready:\n{json.dumps(flagged)}\n\n"
                "Revise ONLY these learners' plans: prioritise their weak skills, respect "
                "their weekly capacity, and if the deadline is infeasible say what "
                "deadline would be realistic."
            )
            replan_raw = await self._run_agent("planner", replan_prompt)
            state.replans = extract_json(_section_after(replan_raw, "PLANS:"))
            yield Event(
                "6c. Revised plans (replan loop)", "Study-Plan-Generator",
                replan_raw, state.replans,
            )

        # 7. Manager insights: aggregate, privacy-conscious summary.
        state.insights = await self._run_agent(
            "insights",
            f"Goal: {json.dumps(state.goal)}\n"
            f"Capacity report: {report_json}\n"
            f"Assessment results: {json.dumps(state.assessment)}\n"
            f"Replans issued: {json.dumps(state.replans)}\n"
            "Produce the manager readiness summary.",
        )
        yield Event("7. Manager insights", "Manager-Insights-Agent", state.insights)
