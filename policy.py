"""Retrieve active policy evidence and expose one read-only catalog tool."""
import json
from datetime import date
from pathlib import Path

POLICIES = json.loads(Path(__file__).with_name("policies.json").read_text(encoding="utf-8"))

def brief(topic, as_of):
    day = date.fromisoformat(as_of)
    entries = [
        row for row in POLICIES
        if row["topic"] == topic and date.fromisoformat(row["from"]) <= day
        and (row["until"] is None or day < date.fromisoformat(row["until"]))
    ]
    return entries

def catalog(topic):
    return sorted({row["owner"] for row in POLICIES if row["topic"] == topic})
