"""Semantic-layer and simulation evals: ontology lookups must be exact and
the simulated assessment results must be deterministic for reproducible demos."""

import json

from tools.assessment_sim import simulate_practice_results, simulate_team_practice_results
from tools.ontology import get_certification, get_role_requirements


def test_certification_lookup():
    cert = json.loads(get_certification("az-204"))
    assert cert["id"] == "AZ-204"
    assert cert["pass_threshold"] == 75
    assert "Azure Functions" in cert["skills"]


def test_unknown_certification_lists_known_ids():
    result = json.loads(get_certification("XX-999"))
    assert "error" in result and "AZ-204" in result["known"]


def test_role_lookup():
    role = json.loads(get_role_requirements("Cloud Engineer"))
    assert role["primary_certification"] == "AZ-204"


def test_simulation_is_deterministic():
    a = simulate_practice_results("L-1001", "AZ-204")
    b = simulate_practice_results("L-1001", "AZ-204")
    assert a == b


def test_simulation_scores_bounded_and_centered():
    result = simulate_practice_results("L-1002", "AZ-204")
    assert all(0 <= score <= 100 for score in result["skill_scores"].values())
    assert abs(result["overall_score"] - 82) <= 10  # near the learner's practice average


def test_team_simulation_covers_team():
    rows = json.loads(simulate_team_practice_results("TEAM-A", "AZ-204"))
    assert len(rows) == 5
    assert {row["learner_id"] for row in rows} == {"L-1001", "L-1002", "L-1003", "L-1004", "L-1005"}


def test_json_extraction_handles_llm_noise():
    from tools.jsonutil import extract_json

    messy = "Here is the plan:\n```json\n[{\"learner_id\": \"L-1001\"}]\n```\nHope this helps!"
    assert extract_json(messy) == [{"learner_id": "L-1001"}]
