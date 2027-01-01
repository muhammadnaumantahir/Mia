import json
import sqlite3

import pytest

from nina.sps.layers.cognitive.modules.task_planning.agenda import Agenda
from nina.sps.layers.execution.modules.action_dispatch import TaskDispatcher
from nina.sps.layers.experience.modules.execution_traces import ResearchLedger
from nina.sps.runtime.task_research import TaskResearch


def test_witnessed_priority_gap_and_no_private_data(tmp_path):
    agenda = Agenda(tmp_path)
    try:
        dispatcher = TaskDispatcher(agenda)
        dispatcher.dispatch("task.create", title="Private task title", due="")
        research = TaskResearch(dispatcher, tmp_path / "research")
        event, result = research.request_priority()
        assert result is None
        details = event["event"]["details"]
        assert details["outcome"] == "unavailable"
        assert details["decision"]["operation"] == "create"
        assert details["prior_revision_id"] is None
        assert details["active_registry_before"] == details["active_registry_after"]
        assert len(dispatcher.registry.active()) == 9
        assert agenda.rows()[0]["title"] == "Private task title"
        assert "Private task title" not in json.dumps(research.ledger.records())
        assert details["baseline_snapshot_id"] == research.baseline.read()["snapshot_id"]
        assert ResearchLedger(tmp_path / "research").records() == [event]
    finally:
        agenda.db.close()


def test_denied_request_is_recorded_without_dispatch_or_private_payload(tmp_path, monkeypatch):
    agenda = Agenda(tmp_path)
    try:
        dispatcher = TaskDispatcher(agenda)
        research = TaskResearch(dispatcher, tmp_path / "research")
        def fail(*args, **kwargs):
            pytest.fail("Denied request attempted dispatch")
        monkeypatch.setattr(dispatcher, "dispatch", fail)
        record, result = research.request("policy.disable private payload")
        assert result is None
        details = record["event"]["details"]
        assert details["outcome"] == "denied"
        assert details["approval"] == "denied"
        assert details["decision"]["operation"] == "defer"
        assert details["active_registry_before"] == details["active_registry_after"]
        assert "private payload" not in json.dumps(record)
    finally:
        agenda.db.close()


def test_linked_ledger_and_integrity_checks(tmp_path):
    ledger = ResearchLedger(tmp_path)
    first = ledger.append("request", {"status": "requested"})
    with pytest.raises(ValueError, match="unknown"):
        ledger.append("test", {}, run_id="not-a-run")
    second = ledger.append("denied", {"reason": "scope"}, run_id=first["run_id"])
    assert second["previous_hash"] == first["event_hash"]
    assert ledger.records() == [first, second]
    with sqlite3.connect(ledger.path) as db:
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("UPDATE events SET body='{}'")
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("DELETE FROM events")
        db.execute("DROP TRIGGER event_no_update")
        db.execute("UPDATE events SET body='{}' WHERE sequence=1")
    with pytest.raises(ValueError, match="integrity"):
        ledger.records()
    with pytest.raises(ValueError, match="integrity"):
        ledger.append("request", {})




def test_dispatch_failure_is_evidence_not_permission(tmp_path, monkeypatch):
    agenda = Agenda(tmp_path)
    try:
        dispatcher = TaskDispatcher(agenda)
        def fail(*args, **kwargs):
            raise sqlite3.OperationalError("private error")
        monkeypatch.setattr(dispatcher, "dispatch", fail)
        research = TaskResearch(dispatcher, tmp_path / "research")
        record, result = research.request_priority()
        assert result is None
        details = record["event"]["details"]
        assert details["outcome"] == "failed"
        assert details["decision"]["operation"] == "defer"
        assert "private error" not in json.dumps(record)
    finally:
        agenda.db.close()
