"""Trusted, deterministic task fixture and executable baseline acceptance oracle."""

from datetime import datetime
from tempfile import TemporaryDirectory

from nina.sps.layers.cognitive.modules.task_planning.agenda import Agenda
from nina.sps.layers.execution.modules.action_dispatch import CapabilityUnavailable, TaskDispatcher

FIXTURE = (
    ("No deadline", ""),
    ("Later", "2030-04-06 12:00"),
    ("Due", "2030-04-05 12:00"),
)
NOW = datetime(2030, 4, 5, 12, 0)
PRIORITY_CAPABILITY = "task.prioritize"
SUITE = "nina.task.baseline.v1"


def verify_baseline():
    """Exercise the real persisted dispatcher in a disposable database."""
    checks = {}

    def check(name, condition):
        checks[name] = bool(condition)
        if not condition:
            raise ValueError(f"Baseline acceptance failed: {name}")

    with TemporaryDirectory() as temp:
        agenda = Agenda(temp)
        try:
            dispatch = TaskDispatcher(agenda).dispatch
            for title, due in FIXTURE:
                dispatch("task.create", title=title, due=due)
            rows = dispatch("task.list")
            check("persisted list", [row["title"] for row in rows] == ["Due", "Later", "No deadline"])
            key = rows[0]["id"]
            check("due reminder", dispatch("task.reminder", now=NOW)["id"] == key)
            dispatch("task.snooze", key=key, now=NOW)
            check("snooze", not dispatch("task.reminder", now=NOW))
            dispatch("task.edit", key=key, title="Edited", due=FIXTURE[2][1])
            check("edit", dispatch("task.reminder", now=NOW)["title"] == "Edited")
            dispatch("task.dismiss", key=key)
            check("dismiss", not dispatch("task.reminder", now=NOW))
            dispatch("task.complete", key=key)
            check("complete", dispatch("task.list")[-1]["done"] == 1)
            dispatch("task.reopen", key=key)
            check("reopen", dispatch("task.reminder", now=NOW)["id"] == key)
            dispatch("task.remove", key=key)
            check("remove", len(dispatch("task.list")) == 2)
            try:
                dispatch(PRIORITY_CAPABILITY)
            except CapabilityUnavailable:
                check("priority gap", True)
            else:
                check("priority gap", False)
        finally:
            agenda.db.close()
        persisted = Agenda(temp)
        try:
            check("restart persistence", len(persisted.rows()) == 2)
        finally:
            persisted.db.close()
    return {"suite": SUITE, "checks": checks, "fixture": FIXTURE, "as_of": NOW.isoformat()}
