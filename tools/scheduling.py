"""Deterministic capacity and feasibility maths used by the Study Plan
Generator. Keeping this logic out of the LLM makes plans reproducible and
unit-testable; the agent reasons over these numbers instead of inventing
them."""

import json
from datetime import date, datetime
from typing import Annotated

from pydantic import Field

from tools.data_store import learners, ontology, work_signals

MAX_WEEKLY_STUDY_HOURS = 10.0  # 2h/day cap over a 5-day week (org rule)


def weekly_study_capacity(meeting_hours: float, focus_hours: float) -> float:
    """Estimate sustainable weekly study hours from work signals.

    Heuristic mirroring the synthetic workload-insights report: roughly 30%
    of focus time can be repurposed for study, plus a small share of any
    unscheduled time in a 40-hour week. Heavy meeting load erodes capacity.
    Capped by the organisation's 2-hours-per-day rule.
    """
    unscheduled = max(0.0, 40.0 - meeting_hours - focus_hours)
    capacity = 0.3 * focus_hours + 0.1 * unscheduled
    if meeting_hours > 20:
        capacity *= 0.8  # context-switching penalty for meeting-heavy weeks
    return round(min(MAX_WEEKLY_STUDY_HOURS, max(0.0, capacity)), 1)


def weeks_until(deadline_iso: str, today: date | None = None) -> float:
    today = today or date.today()
    deadline = datetime.fromisoformat(deadline_iso).date()
    return round(max(0.0, (deadline - today).days / 7.0), 1)


def feasibility(required_hours: float, capacity_per_week: float, weeks: float) -> dict:
    available = round(capacity_per_week * weeks, 1)
    feasible = available >= required_hours and weeks > 0
    return {
        "required_hours": required_hours,
        "weekly_capacity_hours": capacity_per_week,
        "weeks_remaining": weeks,
        "available_hours": available,
        "feasible": feasible,
        "shortfall_hours": round(max(0.0, required_hours - available), 1),
    }


def compute_team_capacity_report(
    certification_id: Annotated[str, Field(description="Certification id, e.g. AZ-204")],
    team_id: Annotated[str, Field(description="Team id, e.g. TEAM-A")],
    deadline_iso: Annotated[str, Field(description="Target exam date as YYYY-MM-DD")],
) -> str:
    """Compute, per team member, the deterministic capacity and feasibility
    numbers for reaching a certification by the deadline: weekly study
    capacity derived from work signals, remaining study hours (recommended
    hours minus hours already studied), and whether the deadline is feasible.
    Use these numbers as hard constraints when building study plans."""
    cert = next(
        (c for c in ontology()["certifications"] if c["id"].lower() == certification_id.lower()),
        None,
    )
    if cert is None:
        return json.dumps({"error": f"Unknown certification '{certification_id}'"})

    signals_by_emp = {w["employee_id"]: w for w in work_signals()}
    weeks = weeks_until(deadline_iso)
    report = []
    for learner in learners():
        if learner["team"].lower() != team_id.lower():
            continue
        signals = signals_by_emp.get(learner["employee_id"])
        # Missing signals are a data-integrity gap: fall back to org-average
        # assumptions but flag it, so downstream agents do not present an
        # assumed capacity as a measured one.
        signals_available = signals is not None
        signals = signals or {}
        capacity = weekly_study_capacity(
            signals.get("meeting_hours_per_week", 20),
            signals.get("focus_hours_per_week", 10),
        )
        remaining = max(0.0, cert["recommended_hours"] - learner["hours_studied"])
        entry = {
            "learner_id": learner["learner_id"],
            "employee_id": learner["employee_id"],
            "role": learner["role"],
            "practice_score_avg": learner["practice_score_avg"],
            "hours_studied": learner["hours_studied"],
            "remaining_hours": remaining,
            "preferred_learning_slot": signals.get("preferred_learning_slot", "unknown"),
            "signals_available": signals_available,
            **feasibility(remaining, capacity, weeks),
        }
        if not signals_available:
            entry["notes"] = "work signals unavailable; capacity is an org-average assumption"
        report.append(entry)
    if not report:
        return json.dumps({"error": f"No learners found for team '{team_id}'"})
    return json.dumps({"certification": cert["id"], "deadline": deadline_iso, "team": team_id, "members": report})
