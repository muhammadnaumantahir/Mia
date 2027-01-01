import hashlib
import sqlite3
from datetime import datetime

import pytest

from nina.sps.layers.cognitive.modules.task_planning.agenda import Agenda
from nina.sps.layers.execution.modules.action_dispatch import CapabilityUnavailable, TaskDispatcher
from nina.sps.layers.knowledge.modules.snapshot_management.baseline import BaselineStore
from nina.sps.layers.software_dna.modules.capability_registry import TaskCapabilityRegistry
from nina.sps.layers.verification.modules.validation.baseline_tasks import verify_baseline


def test_registry_is_stable_and_only_executable_baseline():
    first = TaskCapabilityRegistry()
    second = TaskCapabilityRegistry()
    assert first.export() == second.export()
    assert len(first.active()) == 9
    assert first.resolve("task.prioritize") is None
    assert len({cap.revision_id for cap in first.active()}) == 9


def test_real_baseline_acceptance():
    assert all(verify_baseline()["checks"].values())


def test_dispatch_fails_closed_without_mutation(tmp_path):
    agenda = Agenda(tmp_path)
    try:
        dispatcher = TaskDispatcher(agenda)
        with pytest.raises(CapabilityUnavailable):
            dispatcher.dispatch("task.prioritize")
        with pytest.raises(CapabilityUnavailable):
            dispatcher.dispatch("db.execute", sql="DROP TABLE tasks")
        with pytest.raises(ValueError):
            dispatcher.dispatch("task.create", title="Task", due="", unexpected=True)
        assert dispatcher.dispatch("task.list") == []
    finally:
        agenda.db.close()




def test_frozen_baseline_is_idempotent_and_source_derived(tmp_path):
    store = BaselineStore(tmp_path)
    first = store.freeze()
    assert store.freeze() == first == BaselineStore(tmp_path).read()
    assert len(first["manifest"]) == 10
    assert len(first["registry"]) == 9
    assert not first["graph"]["issues"]
    assert first["model_configuration"]["provider"] is None
    assert first["verification"]["checks"]["priority gap"]
    for source in first["source"].values():
        assert hashlib.sha256(source["text"].encode()).hexdigest() == source["sha256"]
    for module in first["graph"]["modules"]:
        assert module["path"] in first["source"]
    with sqlite3.connect(store.path) as db:
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("UPDATE baseline SET payload='{}'")
        with pytest.raises(sqlite3.IntegrityError):
            db.execute("DELETE FROM baseline")


def test_baseline_detects_corruption(tmp_path):
    store = BaselineStore(tmp_path)
    store.freeze()
    with sqlite3.connect(store.path) as db:
        db.execute("DROP TRIGGER baseline_no_update")
        db.execute("UPDATE baseline SET payload='{}'")
    with pytest.raises(ValueError, match="integrity"):
        store.read()
