"""Trusted local creation, improvement, repair and rollback transaction."""

import ast
import hashlib
import re
from dataclasses import asdict, replace

from nina.sps.layers.experience.modules.feedback_evidence import (
    importance_preferences, observed_pressure, task_reference,
)
from nina.sps.layers.governance.modules.approval_gates import require_tested_review
from nina.sps.layers.knowledge.modules.code_knowledge_graph.storage.revisions import (
    capture_revision, materialize, package_root,
)
from nina.sps.layers.knowledge.modules.snapshot_management.baseline import capture_sources
from nina.sps.layers.knowledge.modules.validation_knowledge.status_sync import stage_status
from nina.sps.layers.meta_learning.modules.strategy_selection import feedback_strategy
from nina.sps.layers.software_dna.modules.capability_model import Capability
from nina.sps.layers.verification.modules.validation.importance_tasks import verify_importance
from nina.sps.layers.verification.modules.validation.priority_tasks import verify_priority

CAPABILITY_ID = "task.prioritize"
SOURCE_PATH = "generated/task_priority.py"
V2 = "nina.task.priority.v2"


def source_digest(source):
    return hashlib.sha256(source.encode()).hexdigest()


def capability_for(source, verification, parent=None):
    sha = source_digest(source)
    identity = f"{CAPABILITY_ID}:{sha}:{verification['suite_sha256']}"
    parent_id = parent["revision_id"] if parent else None
    if parent_id:
        identity += ":" + parent_id
    return Capability(
        capability_id=CAPABILITY_ID,
        intent="Classify and order persisted tasks by deadline status",
        owner="L8.capability_creation",
        inputs=(),
        output="task rows with priority category",
        source_path=SOURCE_PATH,
        source_sha256=sha,
        verification_contract=verification["suite"],
        revision_id=source_digest(identity),
        origin="generated",
        parent_revision_id=parent_id,
        version=parent["version"] + 1 if parent else 1,
    )


def _head(records):
    return records[-1]["event_hash"] if records else ""


def _run(records, run_id):
    run = [row for row in records if row["run_id"] == run_id]
    if not run:
        raise ValueError("Unknown research run.")
    return run


def _verify(source, importance):
    return verify_importance(source) if importance else verify_priority(source)


def _details(record):
    return record["event"]["details"]


def _revision(record):
    return _details(record)["resulting_revision_id"] if record else None


class PriorityLifecycle:
    """All active generated state is derived from atomic, immutable ledger events."""

    def __init__(self, dispatcher, ledger, baseline):
        self.dispatcher = dispatcher
        self.ledger = ledger
        self.baseline = baseline

    def _stage(self, capability, source, verification, operation, active):
        baseline = self.baseline.read()
        if baseline is None:
            raise ValueError("Frozen baseline required before promotion.")
        registry = [row for row in self.dispatcher.registry.export()
                    if row["capability_id"] != CAPABILITY_ID]
        core = capture_sources(package_root())
        old_registry = registry + ([_details(active)["capability"]] if active else [])
        before = capture_revision(
            baseline, old_registry, "observed_before",
            (SOURCE_PATH, _details(active)["source"]) if active else None, sources=core,
        )
        tested = asdict(replace(capability, lifecycle="tested"))
        candidate = capture_revision(
            baseline, registry + [tested], "candidate", (SOURCE_PATH, source), sources=core,
        )
        activated = capture_revision(
            baseline, registry + [asdict(capability)], "active", (SOURCE_PATH, source), sources=core,
        )
        patch = stage_status(asdict(capability), verification, activated["snapshot_id"], operation)
        if capture_sources(package_root()) != core:
            raise ValueError("Protected source changed during revision staging.")
        return before, candidate, activated, patch

    @staticmethod
    def active_record(records):
        active = None
        activations = {}
        for record in records:
            kind = record["event"]["kind"]
            if kind == "priority_activated":
                active = record
                activations[record["event_id"]] = record
            elif kind == "priority_reverted":
                restored = _details(record).get("restored_activation_event_id")
                active = activations.get(restored)
                if restored and active is None:
                    raise ValueError("Rollback checkpoint missing.")
        return active

    @staticmethod
    def _check_record(record):
        details = _details(record)
        stored = details["capability"]
        source = details["source"]
        evidence = _verify(source, stored["verification_contract"] == V2)
        capability = capability_for(source, evidence, details.get("parent_capability"))
        if not evidence["passed"] or stored != {**asdict(capability), "inputs": list(capability.inputs)}:
            raise ValueError("Active priority revision could not be revalidated.")
        return capability

    def restore(self, records=None):
        self.dispatcher.restore_priority(None)
        records = self.ledger.records() if records is None else records
        active = self.active_record(records)
        if active is None:
            return None
        capability = self._check_record(active)
        snapshot = _details(active).get("active_snapshot")
        if snapshot:
            frozen = materialize(self.baseline.read(), snapshot)
            retained = frozen["source"].get(SOURCE_PATH)
            if not retained or retained["sha256"] != capability.source_sha256:
                raise ValueError("Active source snapshot disagrees with registry.")
        self.dispatcher.restore_priority(
            capability, _details(active)["source"], importance_preferences(records)
        )
        return capability

    def feedback(self, task_id, important):
        records = self.ledger.records()
        capability = self.restore(records)
        if capability is None or type(important) is not bool:
            raise ValueError("An active priority capability and boolean feedback are required.")
        task = next((row for row in self.dispatcher.dispatch(CAPABILITY_ID)
                     if row["id"] == task_id and not row["done"]), None)
        if task is None:
            raise ValueError("Choose an unfinished persisted task.")
        record = self.ledger.append("importance_feedback", {
            "task_reference": task_reference(task_id), "important": important,
            "prior_revision_id": capability.revision_id,
            "expressed_importance": "importance" in task,
            "requirements": {"C05": "persistent feedback", "C06": "observed capability limitation"},
            "documentation_sync": "not_required_no_change",
        }, expected_head=_head(records))
        self.restore()
        return record

    def request_improvement(self):
        records = self.ledger.records()
        active = self.active_record(records)
        if active is None:
            raise ValueError("An active priority revision is required.")
        capability = self.restore(records)
        eligible = {task_reference(row["id"]) for row in self.dispatcher.dispatch("task.list")
                    if not row["done"]}
        unserved = observed_pressure(records, capability.revision_id, eligible)
        strategy = feedback_strategy(
            unserved=unserved, supports_importance=capability.verification_contract == V2
        )
        return self.ledger.append("growth_decision", {
            "trigger": "importance feedback evaluation", "capability_id": CAPABILITY_ID,
            "goal": "Respect task importance while preserving deadline classification",
            "why": {"classification": "feedback", "explanation": strategy["reason"]},
            "what": {"classification": "behavioral", "explanation": "Add importance within deadline groups."},
            "when": {"classification": "feedback", "explanation": "User requested evaluation."},
            "how": {"classification": "behavioral evolution", "explanation": "Evaluate alternatives before generation."},
            "outcome": "unserved_feedback" if unserved else "no_unserved_feedback",
            "decision": strategy, "unserved_feedback_count": unserved,
            "prior_revision_id": capability.revision_id,
            "baseline_snapshot_id": _details(active)["baseline_snapshot_id"],
            "baseline_priority": _verify(_details(active)["source"], True),
            "prior_contract_verification": _verify(_details(active)["source"], capability.verification_contract == V2),
            "target_importance": True,
            "requirements": {"C05": "saved feedback", "C06": "compared reuse/adapt/improve/defer"},
            "layer_trace": [{"layer": "L5", "action": "retrieve feedback"},
                            {"layer": "L6", "action": "evaluate alternatives"},
                            {"layer": "L8", "action": strategy["operation"]}],
            "documentation_sync": "not_required_no_change",
        }, expected_head=_head(records))

    def request_repair(self):
        records = self.ledger.records()
        active = self.active_record(records)
        if active is None:
            raise ValueError("An active priority revision is required.")
        capability = self.restore(records)
        source = _details(active)["source"]
        # Fault injection edits only an isolated source copy; stable dispatch is untouched.
        tree = ast.parse(source)
        tree.body[0].body = [ast.Return(value=ast.Constant(value="due"))]
        faulty = ast.unparse(ast.fix_missing_locations(tree)) + "\n"
        target_importance = capability.verification_contract == V2
        evidence = _verify(faulty, target_importance)
        if evidence["passed"]:
            raise ValueError("No failure was witnessed; repair refused.")
        return self.ledger.append("growth_decision", {
            "trigger": "controlled isolated fault injection", "capability_id": CAPABILITY_ID,
            "goal": "Repair an isolated faulty task priority module without changing its contract",
            "why": {"classification": "quality issue", "explanation": "Trusted oracle witnessed failure."},
            "what": {"classification": "behavioral", "explanation": "Repair only the faulty module copy."},
            "when": {"classification": "metric", "explanation": "Explicit controlled fault experiment."},
            "how": {"classification": "pruning/stabilization", "explanation": "Regenerate and regress against stable contract."},
            "outcome": "witnessed_failure",
            "decision": {"operation": "repair", "reason": "Isolated reference checks failed.",
                         "alternatives": {"reuse": "Faulty copy failed", "adapt": "Cannot repair source",
                                          "repair": "Verified replacement", "defer": "Preserve stable active source"}},
            "prior_revision_id": capability.revision_id,
            "baseline_snapshot_id": _details(active)["baseline_snapshot_id"],
            "faulty_source": faulty, "faulty_sha256": source_digest(faulty),
            "baseline_priority": evidence, "target_importance": target_importance,
            "requirements": {"C09": "actual failed isolated oracle", "P07": "stable source preserved"},
            "layer_trace": [{"layer": "L9", "action": "run fault oracle"},
                            {"layer": "L8", "action": "repair decision"}],
            "documentation_sync": "not_required_no_change",
        }, expected_head=_head(records))

    def prompt_context(self, run_id):
        records = self.ledger.records()
        initial = _details(_run(records, run_id)[0])
        operation = initial["decision"]["operation"]
        if operation == "create":
            return None
        active = self.active_record(records)
        if active is None or _revision(active) != initial["prior_revision_id"]:
            raise ValueError("Active revision changed; evaluate again.")
        return {
            "source": initial.get("faulty_source", _details(active)["source"]),
            "importance": initial["target_importance"],
        }

    def propose(self, run_id, source, *, provider, model):
        records = self.ledger.records()
        run = _run(records, run_id)
        initial = _details(run[0])
        operation = initial["decision"]["operation"]
        active = self.active_record(records)
        parent = _details(active)["capability"] if active else None
        prior = initial.get("prior_revision_id")
        if (
            run[-1]["event"]["kind"] != "growth_decision"
            or operation not in ("create", "improve", "repair")
            or _revision(active) != prior or (operation == "create") != (active is None)
        ):
            raise ValueError("A fresh witnessed structural decision with matching active revision is required.")
        if provider not in ("ollama", "colibri") or not re.fullmatch(r"[A-Za-z0-9_.:/-]{1,128}", model):
            raise ValueError("Choose a configured local coding model.")
        if not isinstance(source, str):
            raise ValueError("A source module is required.")
        importance = initial.get("target_importance", False)
        verification = _verify(source, importance)
        if active:
            changed = source_digest(source) != parent["source_sha256"]
            verification["checks"]["source changed"] = changed
            verification["passed"] = verification["passed"] and changed
        details = {
            "capability_id": CAPABILITY_ID, "source_path": SOURCE_PATH, "operation": operation,
            "source_sha256": source_digest(source), "verification": verification,
            "baseline_snapshot_id": initial["baseline_snapshot_id"],
            "baseline_priority": initial.get("baseline_priority", {
                "suite": verification["suite"], "outcome": initial["outcome"],
                "passed": False, "reason": "Priority operation was unavailable; no result to score.",
            }),
            "model": {"provider": provider, "model": model},
            "prior_revision_id": prior, "parent_capability": parent,
            "documentation_sync": "not_promoted",
        }
        if verification["passed"]:
            capability = capability_for(source, verification, parent)
            before, candidate, activated, patch = self._stage(
                capability, source, verification, operation, active
            )
            details.update({
                "before_snapshot": before, "candidate_snapshot": candidate,
                "intended_active_snapshot_id": activated["snapshot_id"], "status_patch": patch,
                "source": source, "candidate_revision_id": capability.revision_id,
                "status_delta": (
                    f"| task.prioritize | {operation} | {capability.revision_id} | "
                    f"{verification['suite']} | {len(verification['checks'])} checks passed |\n"
                ), "approval": "required",
            })
        else:
            details["approval"] = "blocked"
        kind = "candidate_tested" if verification["passed"] else "candidate_failed"
        return self.ledger.append(kind, details, run_id=run_id, expected_head=_head(records))

    def approve(self, run_id, review_hash):
        records = self.ledger.records()
        record = _run(records, run_id)[-1]
        details = require_tested_review(record, review_hash)
        if _revision(self.active_record(records)) != details["prior_revision_id"]:
            raise ValueError("Active registry changed; request another review.")
        evidence = _verify(details["source"], details["verification"]["suite"] == V2)
        if (
            not evidence["passed"] or evidence["suite_sha256"] != details["verification"]["suite_sha256"]
            or source_digest(details["source"]) != details["source_sha256"]
        ):
            raise ValueError("Candidate or trusted acceptance suite changed; review again.")
        capability = capability_for(details["source"], evidence, details.get("parent_capability"))
        if capability.revision_id != details["candidate_revision_id"]:
            raise ValueError("Candidate revision identity is stale.")
        previous = self.active_record(records)
        # Revalidate the entire staged source/registry/doc patch, not just the candidate text.
        if not details.get("candidate_snapshot") or not details.get("status_patch"):
            raise ValueError("Legacy proposal lacks source/document review; generate again.")
        before, candidate, active_snapshot, patch = self._stage(
            capability, details["source"], details["verification"], details["operation"], previous
        )
        if (
            before["snapshot_id"] != details["before_snapshot"]["snapshot_id"]
            or candidate["snapshot_id"] != details["candidate_snapshot"]["snapshot_id"]
            or active_snapshot["snapshot_id"] != details["intended_active_snapshot_id"]
            or patch != details["status_patch"]
        ):
            self.ledger.append("promotion_blocked", {
                "reason": "Protected source or STATUS changed; review again.",
                "resulting_revision_id": _revision(previous),
                "documentation_sync": "stale_review_no_change",
            }, run_id=run_id, expected_head=_head(records))
            raise ValueError("Protected source or STATUS changed; review again.")
        activated = self.ledger.append("priority_activated", {
            **details, "capability": asdict(capability), "active_snapshot": active_snapshot,
            "resulting_revision_id": capability.revision_id,
            "approval": "explicit", "review_event_id": record["event_id"],
            "review_event_hash": review_hash,
            "previous_activation_event_id": previous["event_id"] if previous else None,
            "verification_on_approval": evidence,
            "documentation_sync": "local_reviewed_delta_repo_unpublished",
            "requirements": {
                "C02": "explicit approval", "C08": "new interpreted source",
                "C09": "independent oracle", "P03": "pre-promotion verification",
                "P06": "stable revision identity", "P07": "immutable checkpoint",
            },
        }, run_id=run_id, expected_head=_head(records))
        self.restore()
        return activated

    def cancel(self, run_id, reason="user_cancelled"):
        records = self.ledger.records()
        run = _run(records, run_id)
        if run[-1]["event"]["kind"] not in ("growth_decision", "candidate_tested"):
            raise ValueError("This run is no longer awaiting a decision.")
        if reason not in ("user_cancelled", "model_failed", "settings_changed"):
            raise ValueError("Unknown cancellation reason.")
        return self.ledger.append("candidate_cancelled", {
            "reason": reason, "approval": "denied", "resulting_revision_id": _revision(self.active_record(records)),
            "documentation_sync": "not_required_no_change",
        }, run_id=run_id, expected_head=_head(records))

    def preview_revert(self, revision_id, records=None):
        records = self.ledger.records() if records is None else records
        active = self.active_record(records)
        if active is None or _revision(active) != revision_id:
            raise ValueError("The active revision changed; review again.")
        previous_id = _details(active).get("previous_activation_event_id")
        previous = next((r for r in records if r["event_id"] == previous_id), None)
        if previous_id:
            if previous is None or previous["event"]["kind"] != "priority_activated":
                raise ValueError("Previous revision checkpoint missing.")
            self._check_record(previous)
        baseline = self.baseline.read()
        if baseline is None:
            raise ValueError("Frozen baseline required for rollback.")
        registry = [row for row in self.dispatcher.registry.export()
                    if row["capability_id"] != CAPABILITY_ID]
        core = capture_sources(package_root())
        before = capture_revision(
            baseline, registry + [_details(active)["capability"]], "observed_before",
            (SOURCE_PATH, _details(active)["source"]), sources=core,
        )
        restored = capture_revision(
            baseline, registry + ([_details(previous)["capability"]] if previous else []),
            "reverted", (SOURCE_PATH, _details(previous)["source"]) if previous else None,
            sources=core,
        )
        verified = _details(previous)["verification"] if previous else baseline["verification"]
        patch = stage_status(_details(active)["capability"], verified, restored["snapshot_id"], "revert")
        if capture_sources(package_root()) != core:
            raise ValueError("Protected source changed during rollback staging.")
        return {
            "capability_id": CAPABILITY_ID, "prior_revision_id": revision_id,
            "resulting_revision_id": _revision(previous), "approval": "explicit",
            "activation_event_id": active["event_id"],
            "restored_activation_event_id": previous_id,
            "before_snapshot": before, "active_snapshot": restored,
            "status_patch": patch,
            "documentation_sync": "local_reviewed_delta_repo_unpublished",
            "status_delta": f"| task.prioritize | reverted | {revision_id} | restored {_revision(previous)} |\n",
        }

    def revert(self, revision_id, review=None):
        records = self.ledger.records()
        active = self.active_record(records)
        current_review = self.preview_revert(revision_id, records)
        if review is not None and review != current_review:
            raise ValueError("Rollback source or STATUS changed; review again.")
        record = self.ledger.append(
            "priority_reverted", current_review, run_id=active["run_id"], expected_head=_head(records)
        )
        self.restore()
        return record
