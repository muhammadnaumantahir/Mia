import json

import pytest

from nina.sps.layers.cognitive.modules.task_planning.agenda import Agenda
from nina.sps.layers.execution.modules.action_dispatch import TaskDispatcher
from nina.sps.layers.verification.modules.sandbox_validation.importance_module import ImportanceModule
from nina.sps.layers.verification.modules.validation.importance_tasks import verify_importance
from nina.sps.runtime.task_research import TaskResearch
from tests.test_priority_lifecycle import SOURCE

V2_SOURCE = SOURCE + '\ndef importance(important):\n    return "high" if important else "normal"\n'
REPAIRED_SOURCE = (
    'def priority(due, done, now):\n'
    '    return "completed" if done else "undated" if not due else '
    '"scheduled" if due > now else "due"\n'
    '\ndef importance(important):\n    return "normal" if not important else "high"\n'
)


def activate(research, event, source):
    candidate = research.lifecycle.propose(event["run_id"], source, provider="ollama", model="test-double")
    assert candidate["event"]["kind"] == "candidate_tested"
    return research.lifecycle.approve(event["run_id"], candidate["event_hash"])


def test_feedback_improvement_repair_reuse_and_previous_version(tmp_path):
    agenda = Agenda(tmp_path)
    dispatcher = TaskDispatcher(agenda)
    research = TaskResearch(dispatcher, tmp_path / "research")
    try:
        for title, due in (
            ("Early normal", "2099-01-01 00:00"),
            ("Late important A", "2099-01-02 00:00"),
            ("Late important B", "2099-01-03 00:00"),
            ("Overdue", "2000-01-01 00:00"),
        ):
            dispatcher.dispatch("task.create", title=title, due=due)
        ids = {r["title"]: r["id"] for r in dispatcher.dispatch("task.list")}
        first = activate(research, research.request_priority()[0], SOURCE)
        first_rev = first["event"]["details"]["resulting_revision_id"]
        research.lifecycle.feedback(ids["Late important A"], True)
        # Repeating the same signal is not independent pressure.
        research.lifecycle.feedback(ids["Late important A"], True)
        decision = research.lifecycle.request_improvement()
        assert decision["event"]["details"]["decision"]["operation"] == "defer"
        research.lifecycle.feedback(ids["Late important B"], True)
        decision = research.lifecycle.request_improvement()
        details = decision["event"]["details"]
        assert details["decision"]["operation"] == "improve"
        assert details["unserved_feedback_count"] == 2
        assert len(details["decision"]["alternatives"]) == 4
        second = activate(research, decision, V2_SOURCE)
        second_rev = second["event"]["details"]["resulting_revision_id"]
        assert dispatcher.registry.resolve("task.prioritize").parent_revision_id == first_rev
        assert dispatcher.registry.resolve("task.prioritize").version == 2
        assert len(dispatcher.registry.active()) == 10
        _, rows = research.request_priority()
        assert [r["title"] for r in rows] == ["Overdue", "Late important A", "Late important B", "Early normal"]
        assert [r["priority"] for r in rows] == ["due", "scheduled", "scheduled", "scheduled"]
        assert [r["importance"] for r in rows] == ["normal", "high", "high", "normal"]
        assert research.lifecycle.request_improvement()["event"]["details"]["decision"]["operation"] == "reuse"
        repair = research.lifecycle.request_repair()
        details = repair["event"]["details"]
        assert not details["baseline_priority"]["passed"]
        assert details["prior_revision_id"] == second_rev
        assert dispatcher.registry.resolve("task.prioritize").revision_id == second_rev
        # A verified repair uses genuinely different executable source.
        third = activate(research, repair, REPAIRED_SOURCE)
        third_rev = third["event"]["details"]["resulting_revision_id"]
        assert dispatcher.registry.resolve("task.prioritize").version == 3
        assert dispatcher.registry.resolve("task.prioritize").parent_revision_id == second_rev
        assert research.request_priority()[1] == rows
        # Persisted replay restores v3 then both historical checkpoints.
        reopened = TaskResearch(TaskDispatcher(agenda), tmp_path / "research")
        assert reopened.dispatcher.registry.resolve("task.prioritize").revision_id == third_rev
        reopened.lifecycle.revert(third_rev)
        assert reopened.dispatcher.registry.resolve("task.prioritize").revision_id == second_rev
        assert reopened.request_priority()[1] == rows
        reopened.lifecycle.revert(second_rev)
        assert reopened.dispatcher.registry.resolve("task.prioritize").revision_id == first_rev
        assert "importance" not in reopened.request_priority()[1][0]
        assert len(reopened.dispatcher.registry.active()) == 10
        text = json.dumps(reopened.ledger.records())
        assert "Late important A" not in text and ids["Late important A"] not in text
    finally:
        agenda.db.close()


def test_removed_or_unmarked_feedback_does_not_trigger_growth(tmp_path):
    agenda = Agenda(tmp_path)
    dispatcher = TaskDispatcher(agenda)
    research = TaskResearch(dispatcher, tmp_path / "research")
    try:
        activate(research, research.request_priority()[0], SOURCE)
        for name in ("A", "B"):
            dispatcher.dispatch("task.create", title=name, due="")
        a, b = dispatcher.dispatch("task.list")
        research.lifecycle.feedback(a["id"], True)
        research.lifecycle.feedback(b["id"], True)
        research.lifecycle.feedback(b["id"], False)
        assert research.lifecycle.request_improvement()["event"]["details"]["decision"]["operation"] == "defer"
        research.lifecycle.feedback(b["id"], True)
        dispatcher.dispatch("task.remove", key=b["id"])
        assert research.lifecycle.request_improvement()["event"]["details"]["decision"]["operation"] == "defer"
        with pytest.raises(ValueError):
            research.lifecycle.feedback(b["id"], True)
    finally:
        agenda.db.close()


@pytest.mark.parametrize("bad", [
    SOURCE + '\ndef importance(important): return "high"',
    SOURCE + '\ndef importance(important): return "normal" if important else "high"',
    SOURCE + '\ndef importance(important): return "high" if important else open("x")',
    SOURCE + '\ndef importance(important): return "high" if important else "normal"\nimport os',
])
def test_v2_oracle_rejects_wrong_or_unsafe_importance(bad):
    assert not verify_importance(bad)["passed"]


def test_failed_repair_never_changes_active_revision(tmp_path):
    agenda = Agenda(tmp_path)
    dispatcher = TaskDispatcher(agenda)
    research = TaskResearch(dispatcher, tmp_path / "research")
    try:
        active = activate(research, research.request_priority()[0], SOURCE)
        rev = active["event"]["details"]["resulting_revision_id"]
        repair = research.lifecycle.request_repair()
        faulty = repair["event"]["details"]["faulty_source"]
        candidate = research.lifecycle.propose(repair["run_id"], faulty, provider="ollama", model="test-double")
        assert candidate["event"]["kind"] == "candidate_failed"
        with pytest.raises(ValueError):
            research.lifecycle.approve(repair["run_id"], candidate["event_hash"])
        assert dispatcher.registry.resolve("task.prioritize").revision_id == rev
    finally:
        agenda.db.close()
