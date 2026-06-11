"""Shared loaders for the synthetic datasets in data/."""

import json
from functools import lru_cache
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DOCS_DIR = DATA_DIR / "docs"


@lru_cache(maxsize=None)
def load_json(name: str):
    return json.loads((DATA_DIR / name).read_text(encoding="utf-8"))


def learners():
    return load_json("learners.json")


def work_signals():
    return load_json("work_signals.json")


def ontology():
    return load_json("ontology.json")
