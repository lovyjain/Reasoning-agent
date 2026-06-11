"""Simulated learner answers for the assessment loop.

Real learners obviously aren't available in a demo, so per-skill practice
scores are derived deterministically from each learner's synthetic
practice average. Deterministic seeding (md5 of learner id + skill) keeps
demo runs and evaluations reproducible."""

import hashlib
import json

from tools.data_store import learners, ontology


def _skill_offset(learner_id: str, skill: str) -> int:
    digest = hashlib.md5(f"{learner_id}:{skill}".encode()).hexdigest()
    return int(digest[:2], 16) % 21 - 10  # stable offset in [-10, +10]


def simulate_practice_results(learner_id: str, certification_id: str) -> dict:
    """Produce per-skill practice scores for a learner on a certification."""
    learner = next((l for l in learners() if l["learner_id"] == learner_id), None)
    cert = next(
        (c for c in ontology()["certifications"] if c["id"].lower() == certification_id.lower()),
        None,
    )
    if learner is None or cert is None:
        return {"error": f"Unknown learner '{learner_id}' or certification '{certification_id}'"}

    skills = {
        skill: max(0, min(100, learner["practice_score_avg"] + _skill_offset(learner_id, skill)))
        for skill in cert["skills"]
    }
    overall = round(sum(skills.values()) / len(skills), 1)
    return {
        "learner_id": learner_id,
        "certification": cert["id"],
        "overall_score": overall,
        "skill_scores": skills,
        "hours_studied": learner["hours_studied"],
        "pass_threshold": cert["pass_threshold"],
        "weakest_skills": sorted(skills, key=skills.get)[:2],
    }


def simulate_team_practice_results(team_id: str, certification_id: str) -> str:
    """JSON practice results for every learner on a team."""
    rows = [
        simulate_practice_results(l["learner_id"], certification_id)
        for l in learners()
        if l["team"].lower() == team_id.lower()
    ]
    return json.dumps(rows)
