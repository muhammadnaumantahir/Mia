"""Privacy-preserving task-importance feedback projection from the research ledger."""

import hashlib


def task_reference(task_id):
    return hashlib.sha256(task_id.encode()).hexdigest()


def importance_preferences(records):
    preferences = {}
    for row in records:
        if row["event"]["kind"] == "importance_feedback":
            details = row["event"]["details"]
            preferences[details["task_reference"]] = details["important"]
    return preferences


def observed_pressure(records, revision_id, eligible):
    """Count distinct currently marked tasks with witnessed unserved feedback."""
    latest = {}
    for row in records:
        if row["event"]["kind"] == "importance_feedback":
            details = row["event"]["details"]
            latest[details["task_reference"]] = details
    return sum(
        entry["important"] and entry["prior_revision_id"] == revision_id
        and not entry["expressed_importance"]
        for key, entry in latest.items() if key in eligible
    )
