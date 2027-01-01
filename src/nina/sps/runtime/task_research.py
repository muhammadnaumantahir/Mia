"""Cross-layer orchestration of the real task-capability research request."""

import sqlite3

from nina.sps.layers.evolution.modules.growth_decision import decide_growth
from nina.sps.layers.execution.modules.action_dispatch import CapabilityUnavailable
from nina.sps.layers.experience.modules.execution_traces import ResearchLedger
from nina.sps.layers.governance.modules.policy_management import RESEARCH_CAPABILITY, research_scope
from nina.sps.layers.knowledge.modules.snapshot_management.baseline import BaselineStore
from nina.sps.layers.meta_learning.modules.capability_evaluation import evaluate_dispatch
from nina.sps.runtime.priority_lifecycle import PriorityLifecycle


class TaskResearch:
    def __init__(self, dispatcher, folder):
        self.dispatcher = dispatcher
        self.baseline = BaselineStore(folder)
        self.ledger = ResearchLedger(folder)
        self.lifecycle = PriorityLifecycle(dispatcher, self.ledger, self.baseline)
        self.lifecycle.restore()

    def request_priority(self):
        return self.request(RESEARCH_CAPABILITY)

    def request(self, capability_id):
        self.lifecycle.restore()
        permitted = research_scope(capability_id)
        # No private prompts/task titles/IDs in evidence. The allowed goal is
        # a fixed intent; all other requests are recorded as out of scope.
        requested = RESEARCH_CAPABILITY if permitted else "out_of_scope"
        snapshot = self.baseline.freeze()
        before = self.dispatcher.registry.export()
        active = self.dispatcher.registry.resolve(capability_id) if permitted else None
        trace = [
            {"layer": "L2", "action": "check research scope", "permitted": permitted},
            {"layer": "L4", "action": "read baseline", "snapshot_id": snapshot["snapshot_id"]},
            {"layer": "L1", "action": "resolve", "active": bool(active)},
        ]
        result = None
        if permitted:
            trace.append({"layer": "L3", "action": "interpret explicit persisted-task priority goal"})
            try:
                result = self.dispatcher.dispatch(capability_id)
                outcome = "completed"
            except CapabilityUnavailable:
                outcome = "unavailable"
            except (ValueError, OSError, sqlite3.Error):
                outcome = "failed"
            trace.append({"layer": "L10", "action": "dispatch", "outcome": outcome})
        else:
            outcome = "denied"
        fitness = evaluate_dispatch(active=bool(active), outcome=outcome)
        decision = decide_growth(permitted=permitted, fitness=fitness["fitness"])
        after = self.dispatcher.registry.export()
        trace.extend([
            {"layer": "L6", "action": "evaluate dispatch", **fitness},
            {"layer": "L8", "action": "choose growth strategy", "operation": decision["operation"]},
        ])
        event = self.ledger.append("growth_decision", {
            "trigger": "explicit task research request",
            "capability_id": requested,
            "goal": "Prioritize persisted tasks by the approved deadline contract" if permitted
                    else "Unapproved capability request",
            "why": {"classification": "functional deficiency" if outcome == "unavailable"
                    else "governance requirement" if not permitted else "quality issue"
                    if outcome == "failed" else "existing capability",
                    "explanation": decision["reason"]},
            "what": {"classification": "structural" if decision["operation"] == "create" else "none",
                     "explanation": "Propose a scoped task capability; no code changed."
                     if decision["operation"] == "create" else "No structural change."},
            "when": {"classification": "interaction", "explanation": "User-triggered task request."},
            "how": {"classification": "structural expansion" if decision["operation"] == "create"
                    else "preservation", "explanation": "Decision recorded; no candidate promoted."},
            "outcome": outcome, "fitness": fitness, "decision": decision,
            "prior_revision_id": active.revision_id if active else None,
            "resulting_revision_id": active.revision_id if active else None,
            "baseline_snapshot_id": snapshot["snapshot_id"],
            "active_registry_before": before, "active_registry_after": after,
            "layer_trace": trace,
            "model": {"provider": None, "model": None},
            "approval": "not_requested" if permitted else "denied",
            "observed_reuse": bool(outcome == "completed" and active),
            "verification": {"baseline_suite": snapshot["verification"]["suite"],
                             "baseline_checks": snapshot["verification"]["checks"],
                             "candidate": "not_generated"},
            "requirements": {"C01": "explicit scoped goal", "C02": "scope gate",
                             "C11": "decision alternatives", "P09": "registry resolution"},
            "documentation_sync": "not_required_no_change",
        })
        return event, result
