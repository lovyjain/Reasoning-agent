"""Validation evals: intake output is untrusted input and must be checked
before the pipeline consumes it (off-topic requests, unknown entities, and
human-format dates must produce guidance or normalisation, never a crash)."""

from datetime import date

from tools.validation import normalize_deadline, validate_goal


def test_iso_deadline_passes_through():
    assert normalize_deadline("2026-08-15") == "2026-08-15"


def test_human_formats_are_normalised():
    assert normalize_deadline("August 15th, 2026") == "2026-08-15"
    assert normalize_deadline("15 Aug 2026") == "2026-08-15"
    assert normalize_deadline("08/15/2026") == "2026-08-15"


def test_garbage_deadline_falls_back_to_default_window():
    assert normalize_deadline("whenever works", today=date(2026, 1, 1)) == "2026-02-26"
    assert normalize_deadline(None, today=date(2026, 1, 1)) == "2026-02-26"


def test_valid_goal_is_normalised():
    goal, problem = validate_goal(
        {"team_id": "team-a", "certification_id": "az-204", "deadline_iso": "August 15, 2026"}
    )
    assert problem is None
    assert goal == {"team_id": "TEAM-A", "certification_id": "AZ-204", "deadline_iso": "2026-08-15"}


def test_unknown_team_and_cert_produce_guidance():
    goal, problem = validate_goal({"team_id": "TEAM-Z", "certification_id": "XX-999"})
    assert goal is None
    assert "TEAM-Z" in problem and "XX-999" in problem
    assert "TEAM-A" in problem and "AZ-204" in problem  # guidance lists valid options


def test_missing_fields_produce_guidance():
    goal, problem = validate_goal({"team_id": "TEAM-A"})
    assert goal is None and "certification" in problem.lower()


def test_non_dict_input_produces_guidance():
    goal, problem = validate_goal(None)
    assert goal is None and "Known teams" in problem
