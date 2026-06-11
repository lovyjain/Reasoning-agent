"""Lenient JSON extraction from LLM output."""

import json
import re


def extract_json(text: str):
    """Parse the first JSON object or array found in an LLM response.

    Handles fenced code blocks and surrounding prose. Raises ValueError if
    nothing parseable is found.
    """
    fenced = re.search(r"```(?:json)?\s*(.*?)```", text, re.DOTALL)
    candidates = [fenced.group(1)] if fenced else []
    candidates.append(text)
    for candidate in candidates:
        candidate = candidate.strip()
        # Try whichever bracket type opens first, so an outer array is not
        # mistaken for the object nested inside it.
        pairs = sorted(
            (("{", "}"), ("[", "]")),
            key=lambda p: (candidate.find(p[0]) == -1, candidate.find(p[0])),
        )
        for opener, closer in pairs:
            start = candidate.find(opener)
            end = candidate.rfind(closer)
            if start != -1 and end > start:
                try:
                    return json.loads(candidate[start : end + 1])
                except json.JSONDecodeError:
                    continue
    raise ValueError(f"No JSON found in model output: {text[:200]!r}")
