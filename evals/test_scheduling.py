"""Planning evals: capacity maths must respect organisational rules so the
Study Plan Generator can never be talked into an impossible schedule."""

import json
from datetime import date

from tools.scheduling import (
    MAX_WEEKLY_STUDY_HOURS,
    compute_team_capacity_report,
    feasibility,
    weekly_study_capacity,
    weeks_until,
)


def test_capacity_never_exceeds_daily_cap():
    assert weekly_study_capacity(0, 100) <= MAX_WEEKLY_STUDY_HOURS


def test_heavy_meeting_load_reduces_capacity():
    light = weekly_study_capacity(meeting_hours=12, focus_hours=15)
    heavy = weekly_study_capacity(meeting_hours=26, focus_hours=15)
    assert heavy < light


def test_capacity_is_never_negative():
    assert weekly_study_capacity(60, 0) >= 0


def test_weeks_until_deadline():
    assert weeks_until("2026-03-01", today=date(2026, 2, 15)) == 2.0
    assert weeks_until("2026-01-01", today=date(2026, 2, 15)) == 0.0  # past deadline


def test_infeasible_plan_reports_shortfall():
    result = feasibility(required_hours=20, capacity_per_week=2, weeks=4)
    assert not result["feasible"]
    assert result["shortfall_hours"] == 12.0


def test_team_capacity_report_covers_whole_team():
    report = json.loads(compute_team_capacity_report("AZ-204", "TEAM-A", "2026-08-15"))
    assert len(report["members"]) == 5
    for member in report["members"]:
        assert member["weekly_capacity_hours"] <= MAX_WEEKLY_STUDY_HOURS
        assert member["remaining_hours"] >= 0
        assert member["employee_id"].startswith("EMP-")


def test_unknown_team_is_an_error_not_a_hallucination():
    report = json.loads(compute_team_capacity_report("AZ-204", "TEAM-Z", "2026-08-15"))
    assert "error" in report


def test_missing_work_signals_are_flagged_not_masked(monkeypatch):
    """ISSUE-10: assumed capacity must be marked as an assumption."""
    import tools.scheduling as sched

    subset = [w for w in sched.work_signals() if w["employee_id"] != "EMP-003"]
    monkeypatch.setattr(sched, "work_signals", lambda: subset)
    report = json.loads(compute_team_capacity_report("AZ-204", "TEAM-A", "2026-08-15"))
    by_emp = {m["employee_id"]: m for m in report["members"]}
    assert by_emp["EMP-003"]["signals_available"] is False
    assert "assumption" in by_emp["EMP-003"]["notes"]
    assert by_emp["EMP-001"]["signals_available"] is True
    assert "notes" not in by_emp["EMP-001"]
