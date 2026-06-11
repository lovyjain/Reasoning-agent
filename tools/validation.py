"""Validation and normalisation between the intake agent and the pipeline.

LLM output is untrusted input: before any downstream agent or the scheduler
consumes the parsed goal, it is checked against the known teams and
certifications, and the deadline is normalised to ISO format. Invalid or
off-topic requests produce a user-facing guidance message instead of a crash.
"""

import re
from datetime import date, datetime, timedelta

from tools.data_store import learners, ontology

DEFAULT_PLAN_WEEKS = 8

_DATE_FORMATS = (
    "%Y-%m-%d",
    "%Y/%m/%d",
    "%m/%d/%Y",
    "%d/%m/%Y",
    "%B %d, %Y",
    "%b %d, %Y",
    "%d %B %Y",
    "%d %b %Y",
)


def known_teams() -> list[str]:
    return sorted({entry["team"] for entry in learners()})


def known_certifications() -> list[str]:
    return [cert["id"] for cert in ontology()["certifications"]]


def normalize_deadline(value, today: date | None = None) -> str:
    """Coerce a model-emitted deadline into ISO format.

    Accepts ISO dates and common human formats ('August 15th, 2026',
    '15/08/2026'). Anything unparseable falls back to DEFAULT_PLAN_WEEKS
    from today, matching the intake agent's default-deadline rule.
    """
    today = today or date.today()
    fallback = (today + timedelta(weeks=DEFAULT_PLAN_WEEKS)).isoformat()
    if not isinstance(value, str) or not value.strip():
        return fallback
    cleaned = re.sub(r"(\d+)(st|nd|rd|th)\b", r"\1", value.strip())
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(cleaned, fmt).date().isoformat()
        except ValueError:
            continue
    return fallback


def validate_goal(goal) -> tuple[dict | None, str | None]:
    """Validate the intake agent's parsed goal.

    Returns (normalised_goal, None) when actionable, or (None, message)
    with a user-facing guidance message when the request cannot be served.
    """
    teams = known_teams()
    certs = known_certifications()
    help_text = (
        "I can help with team certification readiness — try something like "
        f"'Get TEAM-A ready for AZ-204 by 2026-08-15'. Known teams: {', '.join(teams)}. "
        f"Known certifications: {', '.join(certs)}."
    )
    if not isinstance(goal, dict):
        return None, "I couldn't extract a certification goal from that request. " + help_text

    team = str(goal.get("team_id") or "").strip().upper()
    cert = str(goal.get("certification_id") or "").strip().upper()
    problems = []
    if team not in teams:
        problems.append(f"unknown team '{team or '(none)'}'")
    if cert not in certs:
        problems.append(f"unknown certification '{cert or '(none)'}'")
    if problems:
        return None, f"I couldn't action that request ({'; '.join(problems)}). " + help_text

    return {
        "team_id": team,
        "certification_id": cert,
        "deadline_iso": normalize_deadline(goal.get("deadline_iso")),
    }, None
