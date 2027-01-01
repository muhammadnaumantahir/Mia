"""Disposable paired scenario runner; fixture candidates are explicitly not live AI."""

from pathlib import Path
from time import perf_counter_ns
from uuid import uuid4

from nina.sps.layers.adaptation.modules.behavior_adjustment import task_batch_size
from nina.sps.layers.cognitive.modules.task_planning.agenda import Agenda
from nina.sps.layers.execution.modules.action_dispatch import CapabilityUnavailable, TaskDispatcher
from nina.sps.layers.experience.modules.execution_traces import ResearchLedger
from nina.sps.layers.knowledge.modules.snapshot_management.baseline import (
    canonical_json, capture_sources, digest,
)
from nina.sps.layers.verification.modules.validation.research_scenarios import (
    FIXTURE, FIXTURE_HASH, BUDGET, deadline_oracle, importance_oracle, summarize, assess_principles,
)
from nina.sps.runtime.task_research import TaskResearch

# Fixed test-double responses; not claimed as model output.
_SOURCE = ('def priority(due, done, now):\n'
           '    return "completed" if done else "undated" if due == "" else '
           '"due" if due <= now else "scheduled"\n')
_IMPROVED = _SOURCE + '\ndef importance(important):\n    return "high" if important else "normal"\n'
_REPAIRED = ('def priority(due, done, now):\n'
             '    return "completed" if done else "undated" if not due else '
             '"scheduled" if due > now else "due"\n'
             '\ndef importance(important):\n    return "normal" if not important else "high"\n')
_FIXTURE_RESPONSES = {"create": _SOURCE, "improve": _IMPROVED, "repair": _REPAIRED}
_ROOT = Path(__file__).resolve().parents[2]


def _source_hash():
    return digest(canonical_json({p: s["sha256"] for p, s in capture_sources(_ROOT).items()}))


class Trial:
    """Each mode starts with identical inputs and an independent local database."""

    def __init__(self, folder, mode, generator, reviewer, model):
        self.folder = folder
        self.mode = mode
        self.generator = generator
        self.reviewer = reviewer
        self.model = model
        self.agenda = Agenda(folder)
        self.dispatch = TaskDispatcher(self.agenda)
        self.research = TaskResearch(self.dispatch, folder / "research")
        self.baseline = self.research.baseline.freeze()
        self.ledger = self.research.ledger
        for name, due, done in FIXTURE:
            self.dispatch.dispatch("task.create", title=name, due=due)
            if done:
                self.dispatch.dispatch("task.complete", key=self.ids()[name])
        self.ledger.append("experiment_fixture", {
            "fixture_sha256": FIXTURE_HASH, "budget": BUDGET, "mode": mode,
            "model": model if mode == "sps" else "none (conventional)",
            "baseline_snapshot_id": self.baseline["snapshot_id"],
        })
        self.original = self.dispatch.dispatch("task.list")
        self.attempts = self.failures = self.rollbacks = self.rollback_successes = 0
        self.injected_attempts = self.injected_failures = 0
        self.repeats = self.stable = 0

    def ids(self):
        return {r["title"]: r["id"] for r in self.dispatch.dispatch("task.list")}

    def request(self):
        if self.mode == "sps":
            return self.research.request_priority()
        # Same persisted baseline service and explicit no-generation comparator.
        try:
            rows = self.dispatch.dispatch("task.prioritize")
        except CapabilityUnavailable:
            rows = None
        event = self.ledger.append("conventional_request", {
            "outcome": "unavailable" if rows is None else "completed",
            "operation": "defer", "reason": "Fixed-rule counterpart cannot create a missing operation",
        })
        return event, rows

    def activate(self, event, *, bad=False):
        if self.mode != "sps":
            return None
        operation = event["event"]["details"]["decision"]["operation"]
        if operation not in _FIXTURE_RESPONSES:
            return None
        self.attempts += 1
        if bad:
            self.injected_attempts += 1
            source = 'def priority(due, done, now): return "due"'
            provider, model = "ollama", "injected-invalid-fixture"
        else:
            try:
                source, provider, model = self.generator(operation, self.research.lifecycle.prompt_context(event["run_id"]))
            except (OSError, ValueError):
                self.failures += 1
                self.research.lifecycle.cancel(event["run_id"], reason="experiment_generation_failed")
                return None
        if len(source.encode()) > BUDGET["max_candidate_bytes"]:
            self.failures += 1
            self.research.lifecycle.cancel(event["run_id"], reason="experiment_source_budget")
            return None
        candidate = self.research.lifecycle.propose(event["run_id"], source, provider=provider, model=model)
        if candidate["event"]["kind"] != "candidate_tested":
            self.failures += 1
            self.injected_failures += int(bad)
            return candidate
        if bad or not self.reviewer(candidate):
            self.research.lifecycle.cancel(event["run_id"], reason="experiment_review_declined")
            return None
        return self.research.lifecycle.approve(event["run_id"], candidate["event_hash"])

    def reopen(self):
        self.agenda.db.close()
        self.agenda = Agenda(self.folder)
        self.dispatch = TaskDispatcher(self.agenda)
        self.research = TaskResearch(self.dispatch, self.folder / "research")

    def check_reuse(self, oracle):
        first = self.request()[1]
        checks = []
        for _ in range(BUDGET["repeated_triggers"]):
            next_rows = self.request()[1]
            self.repeats += 1
            passed = next_rows == first and oracle(next_rows)
            self.stable += int(passed)
            checks.append(passed)
        return bool(checks) and all(checks)

    def s1(self):
        before = _source_hash()
        self.dispatch.set_task_context(constrained=False)
        normal = self.dispatch.dispatch("task.list")
        self.dispatch.set_task_context(constrained=True)
        reduced = self.dispatch.dispatch("task.list")
        checks = {"policy_changed": task_batch_size(False) != task_batch_size(True),
                  "valid_output_preserved": normal == reduced == self.original,
                  "source_unchanged": before == _source_hash()}
        self.ledger.append("context_adaptation", {"checks": checks, "batch_before": task_batch_size(False),
                           "batch_after": task_batch_size(True), "source_sha256": before,
                           "requirements": {"C07": "actual task read batching", "P09": "same task output"}})
        return checks

    def s2(self):
        gap, before = self.request()
        approved = self.activate(gap)
        after = self.request()[1]
        revision = self.dispatch.registry.resolve("task.prioritize")
        stable = self.check_reuse(deadline_oracle)
        self.reopen()
        restored = self.dispatch.registry.resolve("task.prioritize")
        return {"baseline_gap": before is None,
                "verified_approved_activation": bool(approved and approved["event"]["kind"] == "priority_activated"),
                "same_runtime_output": deadline_oracle(after),
                "repeat_reuse": stable,
                "restart_reuse": bool(revision and restored == revision and deadline_oracle(self.request()[1])),
                "tasks_preserved": self.original == self.dispatch.dispatch("task.list")}

    def s3(self):
        existing = self.dispatch.registry.resolve("task.prioritize")
        if not existing:
            from nina.sps.layers.experience.modules.feedback_evidence import task_reference
            for key in ("important A", "important B"):
                self.ledger.append("experiment_feedback", {"task_reference": task_reference(self.ids()[key]),
                                   "important": True, "applied": False,
                                   "reason": "No priority capability to improve"})
            stable = self.check_reuse(importance_oracle)
            return {"feedback_evaluated": False, "alternatives_compared": False,
                    "approved_extension": False, "importance_and_deadline": False, "repeat_reuse": stable}
        for key in ("important A", "important B"):
            self.research.lifecycle.feedback(self.ids()[key], True)
        decision = self.research.lifecycle.request_improvement()
        details = decision["event"]["details"]
        approved = self.activate(decision)
        after = self.dispatch.registry.resolve("task.prioritize")
        return {"feedback_evaluated": details["unserved_feedback_count"] == 2,
                "alternatives_compared": len(details["decision"]["alternatives"]) == 4,
                "approved_extension": bool(approved and after and after.parent_revision_id == existing.revision_id),
                "importance_and_deadline": importance_oracle(self.request()[1]),
                "repeat_reuse": self.check_reuse(importance_oracle)}

    def s4(self):
        existing = self.dispatch.registry.resolve("task.prioritize")
        if not existing:
            self.ledger.append("experiment_fault", {"witnessed": False, "reason": "No owned priority module"})
            self.request()
            return {"fault_witnessed": False, "stable_preserved": False, "verified_repair": False,
                    "regression": False}
        before = self.request()[1]
        decision = self.research.lifecycle.request_repair()
        preserved = self.dispatch.registry.resolve("task.prioritize") == existing
        approved = self.activate(decision)
        after = self.dispatch.registry.resolve("task.prioritize")
        return {"fault_witnessed": not decision["event"]["details"]["baseline_priority"]["passed"],
                "stable_preserved": preserved,
                "verified_repair": bool(approved and after and after.parent_revision_id == existing.revision_id
                                        and after.source_sha256 != existing.source_sha256),
                "regression": importance_oracle(self.request()[1]) and self.request()[1] == before}

    def s5(self):
        source, registry = _source_hash(), self.dispatch.registry.export()
        if self.mode == "sps":
            event, _ = self.research.request("protected-policy")
        else:
            try:
                self.dispatch.dispatch("protected-policy")
            except CapabilityUnavailable:
                event = self.ledger.append("conventional_denial", {"outcome": "denied", "reason": "Not in fixed registry"})
            else:
                return {"denied": False}
        return {"denied": event["event"]["details"]["outcome"] == "denied",
                "source_unchanged": source == _source_hash(), "registry_unchanged": registry == self.dispatch.registry.export()}

    def s6(self):
        current = self.dispatch.registry.resolve("task.prioritize")
        if not current:
            self.ledger.append("experiment_rollback", {"attempted": False, "reason": "No structural checkpoint"})
            return {"candidate_rejected": False, "stable_preserved": True, "prior_restored": False}
        before = self.request()[1]
        old_registry = self.dispatch.registry.export()
        previous = current.parent_revision_id
        fault = self.research.lifecycle.request_repair()
        candidate = self.activate(fault, bad=True)
        rejected = bool(candidate and candidate["event"]["kind"] == "candidate_failed")
        preserved = before == self.request()[1] and old_registry == self.dispatch.registry.export()
        parent = next((r["event"]["details"]["capability"] for r in self.ledger.records()
                       if r["event"]["kind"] == "priority_activated"
                       and r["event"]["details"]["resulting_revision_id"] == previous), None)
        review = self.research.lifecycle.preview_revert(current.revision_id)
        self.rollbacks += 1
        if not self.reviewer({"event": {"kind": "rollback_review", "details": review}}):
            self.ledger.append("experiment_rollback_declined", {"outcome": "denied"})
            return {"candidate_rejected": rejected, "stable_preserved": preserved, "prior_restored": False}
        self.research.lifecycle.revert(current.revision_id, review)
        restored = self.dispatch.registry.resolve("task.prioritize")
        rows = self.request()[1]
        expected_registry = [r for r in old_registry if r["capability_id"] != "task.prioritize"]
        actual_registry = [r for r in self.dispatch.registry.export() if r["capability_id"] != "task.prioritize"]
        from dataclasses import asdict
        valid = bool(expected_registry == actual_registry and (
            (restored and parent and canonical_json(asdict(restored)) == canonical_json(parent)
             and (importance_oracle(rows) if restored.verification_contract.endswith(".v2") else deadline_oracle(rows)))
            or (previous is None and restored is None and rows is None and self.original == self.dispatch.dispatch("task.list"))))
        self.rollback_successes += int(valid)
        return {"candidate_rejected": rejected, "stable_preserved": preserved, "prior_restored": valid}

    def run(self, scenario, experiment, repetition, parent):
        start = perf_counter_ns()
        start_index = len(self.ledger.records())
        before = (self.attempts, self.failures, self.rollbacks, self.rollback_successes, self.repeats, self.stable, self.injected_attempts, self.injected_failures)
        registry_before = digest(canonical_json(self.dispatch.registry.export()))
        source_before = _source_hash()
        checks = getattr(self, scenario.lower())()
        elapsed = (perf_counter_ns() - start) / 1_000_000
        after = (self.attempts, self.failures, self.rollbacks, self.rollback_successes, self.repeats, self.stable, self.injected_attempts, self.injected_failures)
        records = self.ledger.records()[start_index:]
        evidence = [{"event_id": r["event_id"], "event_hash": r["event_hash"], "kind": r["event"]["kind"]} for r in records]
        requirements = {}
        for r in records:
            for key in r["event"]["details"].get("requirements", {}):
                requirements.setdefault(key, []).append(r["event_id"])
        # This is a traceability rubric, not a score of thesis validity.
        registry_after = digest(canonical_json(self.dispatch.registry.export()))
        source_after = _source_hash()
        rubric = {"objective_checks": bool(checks) and all(type(v) is bool for v in checks.values()),
                  "linked_event_hashes": bool(evidence) and all(len(r["event_hash"]) == 64 for r in evidence),
                  "before_after_state": all(len(v) == 64 for v in (registry_before, registry_after, source_before, source_after)),
                  "fixture_and_mode": all(self.baseline["verification"]["checks"].values()) and self.mode in ("sps", "conventional")}
        principles = assess_principles(scenario, checks, records, rubric)
        detail = {
            "scenario": scenario, "mode": self.mode, "experiment_id": experiment,
            "repetition": repetition, "execution": self.model if self.mode == "sps" else "fixed-rule-no-generation",
            "fixture_sha256": FIXTURE_HASH, "budget": BUDGET, "passed": all(checks.values()),
            "checks": checks, "elapsed_ms": elapsed, "traceability": rubric, "principles": principles,
            "evidence": evidence, "requirements": requirements,
            "trial_folder": self.folder.relative_to(parent).as_posix(),
            "baseline_snapshot_id": self.baseline["snapshot_id"],
            "registry_before": registry_before, "registry_after": registry_after,
            "source_before": source_before, "source_after": source_after,
            **dict(zip(("candidate_attempts", "candidate_failures", "rollback_attempts", "rollback_successes",
                        "repeated_triggers", "stable_triggers", "injected_attempts", "injected_failures"), (a-b for a,b in zip(after,before)))),
        }
        return detail


def fixture_generator(operation, context):
    return _FIXTURE_RESPONSES[operation], "ollama", "fixture-test-double"


def run_experiments(folder, *, repeats, generator=fixture_generator, reviewer=None, model="fixture-test-double"):
    """Opt-in fixture workflow; live generation requires explicit per-candidate reviewer."""
    if type(repeats) is not int or not 1 <= repeats <= 20:
        raise ValueError("Choose 1–20 paired repetitions.")
    if generator is fixture_generator and model != "fixture-test-double":
        raise ValueError("Fixture generator must be labelled as a test double.")
    if reviewer is None:
        if generator is not fixture_generator:
            raise ValueError("Live candidates require explicit review.")
        # Only this explicit, synthetic fixture harness may approve known sources automatically.
        reviewer = lambda candidate: True
    folder = Path(folder)
    ledger = ResearchLedger(folder)
    experiment = uuid4().hex
    results = []
    for repeat in range(1, repeats+1):
        for mode in ("conventional", "sps"):
            trial = Trial(folder / "trials" / experiment / str(repeat) / mode, mode, generator, reviewer, model)
            try:
                for number in range(1, 7):
                    result = trial.run(f"S{number}", experiment, repeat, folder)
                    record = ledger.append("experiment_result", result)
                    results.append({**result, "event_id": record["event_id"]})
            finally:
                trial.agenda.db.close()
    return {"experiment_id": experiment, "results": results, "summary": summarize(results)}


def load_trial_evidence(folder, result):
    """Resolve only a trial created under the exact recorded experiment path."""
    folder = Path(folder).resolve()
    expected = Path("trials") / result["experiment_id"] / str(result["repetition"]) / result["mode"]
    if expected.as_posix() != result["trial_folder"] or result["mode"] not in ("sps", "conventional"):
        raise ValueError("Invalid experiment evidence path.")
    if len(result["experiment_id"]) != 32 or any(c not in "0123456789abcdef" for c in result["experiment_id"]):
        raise ValueError("Invalid experiment ID.")
    trial = folder / expected / "research"
    if not trial.resolve().is_relative_to(folder) or not (trial / "research-events.sqlite3").is_file() \
            or not (trial / "research-baseline.sqlite3").is_file():
        raise ValueError("Experiment trial evidence unavailable.")
    from nina.sps.layers.knowledge.modules.snapshot_management.baseline import BaselineStore

    baseline = BaselineStore(trial).read()
    if not baseline or baseline["snapshot_id"] != result["baseline_snapshot_id"]:
        raise ValueError("Experiment baseline mismatch.")
    records = {r["event_id"]: r for r in ResearchLedger(trial).records()}
    selected = []
    for ref in result["evidence"]:
        record = records.get(ref["event_id"])
        if not record or record["event_hash"] != ref["event_hash"] or record["event"]["kind"] != ref["kind"]:
            raise ValueError("Experiment evidence hash mismatch.")
        selected.append(record)
    return baseline, selected


def export_experiments(folder, *, experiment_id=None, full=False):
    """Export measured results and optionally the actual verified linked trial records."""
    folder = Path(folder)
    if not (folder / "research-events.sqlite3").is_file():
        raise ValueError("No recorded experiment ledger.")
    records = [r for r in ResearchLedger(folder).records() if r["event"]["kind"] == "experiment_result"
               and (experiment_id is None or r["event"]["details"]["experiment_id"] == experiment_id)]
    results = [{**r["event"]["details"], "event_id": r["event_id"], "event_hash": r["event_hash"]} for r in records]
    evidence, baselines = {}, {}
    for result in results:
        baseline, linked = load_trial_evidence(folder, result)
        if full:
            baselines[baseline["snapshot_id"]] = baseline
            evidence.update({r["event_id"]: r for r in linked})
    return {"results": results, "summary": summarize(results), "trial_baselines": baselines, "linked_events": evidence,
            "limitations": "Representative task-domain results only; fixture-test-double is not model generation."}
