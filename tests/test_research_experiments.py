import json
from pathlib import Path

import pytest

from nina.sps.layers.cognitive.modules.task_planning.agenda import Agenda
from nina.sps.layers.execution.modules.action_dispatch import TaskDispatcher
from nina.sps.layers.experience.modules.execution_traces import ResearchLedger
from nina.sps.layers.verification.modules.validation.research_scenarios import FIXTURE_HASH
from nina.sps.runtime.experiments import export_experiments, fixture_generator, load_trial_evidence, run_experiments


@pytest.fixture(scope="module")
def paired(tmp_path_factory):
    folder = tmp_path_factory.mktemp("paired") / "research"
    report = run_experiments(folder, repeats=2)
    return folder, report


def test_measured_paired_trials_and_export(paired):
    folder, report = paired
    results = report["results"]
    assert len(results) == 24
    assert {r["fixture_sha256"] for r in results} == {FIXTURE_HASH}
    assert len({r["trial_folder"] for r in results}) == 4
    assert all(r["elapsed_ms"] > 0 for r in results)
    assert all(r["source_before"] == r["source_after"] for r in results)
    assert all(all(r["traceability"].values()) for r in results)
    for result in results:
        expected = result["mode"] == "sps" or result["scenario"] in ("S1", "S5")
        assert result["passed"] == expected, result
        assert all(c["event_ids"] for c in result["principles"].values())
    conventional, sps = report["summary"]
    assert conventional["successes"] == 4 and conventional["runs"] == 12
    assert conventional["candidate_failure_rate"] is None
    assert conventional["rollback_success_rate"] is None
    assert sps["successes"] == 12 and sps["runs"] == 12
    assert sps["candidate_attempts"] == 8 and sps["injected_failures"] == 2
    assert sps["candidate_failure_rate"] == .25 and sps["noninjected_failure_rate"] == 0
    assert sps["rollback_success_rate"] == 1
    assert sps["stability_rate"] == 1
    assert all(value["met"] == value["evaluated"] > 0 for value in sps["principle_criteria"].values())
    exported = export_experiments(folder, experiment_id=report["experiment_id"], full=True)
    assert exported["summary"] == report["summary"]
    assert len(exported["trial_baselines"]) == 4
    assert exported["linked_events"]
    for result in exported["results"]:
        assert result["event_hash"]
        for ref in result["evidence"]:
            assert exported["linked_events"][ref["event_id"]]["event_hash"] == ref["event_hash"]
    # No actual personal task database is opened by a trial.
    assert not (folder.parent / "agenda.sqlite3").exists()


def test_trial_evidence_rejects_invalid_path_hash_and_unknown_experiment(paired):
    folder, report = paired
    result = report["results"][-1]
    with pytest.raises(ValueError, match="path"):
        load_trial_evidence(folder, {**result, "trial_folder": "../other"})
    with pytest.raises(ValueError, match="hash"):
        load_trial_evidence(folder, {**result, "evidence": [{**result["evidence"][0], "event_hash": "bad"}]})
    assert export_experiments(folder, experiment_id="unknown")["results"] == []


def test_task_read_policy_uses_actual_bounded_batches(tmp_path, monkeypatch):
    agenda = Agenda(tmp_path)
    dispatch = TaskDispatcher(agenda)
    try:
        for i in range(10):
            dispatch.dispatch("task.create", title=f"Task {i}", due="")
        original = agenda.rows
        sizes = []
        def rows(*, batch_size):
            sizes.append(batch_size)
            return original(batch_size=batch_size)
        monkeypatch.setattr(agenda, "rows", rows)
        dispatch.set_task_context(constrained=False)
        standard = dispatch.dispatch("task.list")
        dispatch.set_task_context(constrained=True)
        assert dispatch.dispatch("task.list") == standard
        assert sizes == [64, 2]
    finally:
        agenda.db.close()


def test_explicit_model_label_and_approval_required(tmp_path):
    with pytest.raises(ValueError, match="labelled"):
        run_experiments(tmp_path, repeats=1, model="live")
    with pytest.raises(ValueError, match="explicit review"):
        run_experiments(tmp_path, repeats=1, generator=lambda *_: ("", "ollama", "x"), model="live")
    with pytest.raises(ValueError, match="1–20"):
        run_experiments(tmp_path, repeats=0)
    assert not (tmp_path / "research-events.sqlite3").exists()


def test_live_generator_loopback_payload_and_bounded_response(monkeypatch):
    from nina.sps.runtime import experiment_model
    requests = []
    class Response:
        def __enter__(self):
            return self
        def __exit__(self, *args):
            pass
        def read(self, size):
            assert size == 65537
            return json.dumps({"message": {"content": "source"}}).encode()
    class Opener:
        def open(self, request, timeout):
            requests.append((request, timeout))
            return Response()
    monkeypatch.setattr(experiment_model, "build_opener", lambda *_: Opener())
    generator = experiment_model.local_ollama_generator("local:4b")
    assert generator("create", None) == ("source", "ollama", "local:4b")
    req, timeout = requests[0]
    assert req.full_url == "http://127.0.0.1:11434/api/chat"
    assert timeout == 120
    assert json.loads(req.data)["options"]["num_predict"] == 512
    with pytest.raises(ValueError):
        experiment_model.local_ollama_generator("invalid model")
