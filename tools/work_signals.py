"""Work IQ simulation: contextual work signals per employee.

In production this layer would be backed by Work IQ / Microsoft 365
signals (calendar load, focus time, collaboration patterns). Here it is
served from synthetic data so the same agent logic is demoable offline.
"""

import json
from typing import Annotated

from pydantic import Field

from tools.data_store import work_signals


def get_work_signals(
    employee_id: Annotated[str, Field(description="Employee id, e.g. EMP-001")],
) -> str:
    """Return work-context signals for one employee: weekly meeting hours,
    focus hours, preferred learning slot, recurring blocked windows, timezone."""
    for entry in work_signals():
        if entry["employee_id"].lower() == employee_id.lower():
            return json.dumps(entry)
    return json.dumps({"error": f"Unknown employee '{employee_id}'"})


def get_team_work_signals(
    employee_ids: Annotated[str, Field(description="Comma-separated employee ids, e.g. 'EMP-001,EMP-002'")],
) -> str:
    """Return work-context signals for several employees at once."""
    wanted = {e.strip().lower() for e in employee_ids.split(",") if e.strip()}
    rows = [e for e in work_signals() if e["employee_id"].lower() in wanted]
    return json.dumps(rows)
