"""Fabric IQ simulation: semantic lookups over the role/certification ontology."""

import json
from typing import Annotated

from pydantic import Field

from tools.data_store import ontology


def get_certification(
    certification_id: Annotated[str, Field(description="Certification id, e.g. AZ-204")],
) -> str:
    """Return the semantic model for a certification: skills measured,
    recommended study hours, pass threshold, prerequisites, and the
    recommended next certification."""
    for cert in ontology()["certifications"]:
        if cert["id"].lower() == certification_id.lower():
            return json.dumps(cert)
    known = [c["id"] for c in ontology()["certifications"]]
    return json.dumps({"error": f"Unknown certification '{certification_id}'", "known": known})


def get_role_requirements(
    role: Annotated[str, Field(description="Organisational role, e.g. Cloud Engineer")],
) -> str:
    """Return the certifications and core skills mapped to a role."""
    for entry in ontology()["roles"]:
        if entry["role"].lower() == role.lower():
            return json.dumps(entry)
    return json.dumps({"error": f"Unknown role '{role}'", "known": [r["role"] for r in ontology()["roles"]]})


def get_readiness_rules() -> str:
    """Return the organisation's readiness and risk rules (pass thresholds,
    study-hour expectations, daily caps, checkpoint cadence)."""
    return json.dumps(ontology()["rules"])
