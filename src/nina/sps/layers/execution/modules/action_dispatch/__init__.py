"""Explicit bounded dispatch for Nina's persisted task operations."""

from datetime import datetime

from nina.sps.layers.adaptation.modules.behavior_adjustment import task_batch_size
from nina.sps.layers.cognitive.modules.task_planning.agenda import FORMAT
from nina.sps.layers.verification.modules.sandbox_validation.priority_module import PriorityModule
from nina.sps.layers.software_dna.modules.capability_registry import TaskCapabilityRegistry


class CapabilityUnavailable(LookupError):
    """A requested executable capability is not active."""


class TaskDispatcher:
    def __init__(self, agenda):
        self.registry = TaskCapabilityRegistry()
        self._agenda = agenda
        self.outcome_listener = None
        self._batch_size = task_batch_size(False)
        self._handlers = {
            "task.create": agenda.add,
            "task.edit": agenda.edit,
            "task.list": self._list,
            "task.reminder": agenda.next_alert,
            "task.snooze": agenda.snooze,
            "task.complete": lambda key: agenda.change(key, "complete"),
            "task.reopen": lambda key: agenda.change(key, "reopen"),
            "task.dismiss": lambda key: agenda.change(key, "dismiss"),
            "task.remove": lambda key: agenda.change(key, "remove"),
        }
        if set(self._handlers) != {cap.capability_id for cap in self.registry.active()}:
            raise RuntimeError("Task dispatcher and baseline registry disagree.")

    def set_task_context(self, *, constrained: bool):
        self._batch_size = task_batch_size(constrained)

    def _list(self):
        return self._agenda.rows(batch_size=self._batch_size)

    def dispatch(self, capability_id: str, **arguments):
        capability = self.registry.resolve(capability_id)
        if capability is None:
            raise CapabilityUnavailable(capability_id)
        if set(arguments) != set(capability.inputs):
            raise ValueError(f"Invalid arguments for {capability_id}")
        succeeded = False
        try:
            result = self._handlers[capability_id](**arguments)
            succeeded = True
            return result
        finally:
            if self.outcome_listener is not None:
                self.outcome_listener(capability, succeeded)

    def restore_priority(self, capability, source=None, preferences=None):
        """Bind the approved data-only module to real task rows, or remove it."""
        if capability is None:
            self.registry.set_priority(None)
            self._handlers.pop("task.prioritize", None)
            return
        import hashlib

        if hashlib.sha256(source.encode()).hexdigest() != capability.source_sha256:
            raise ValueError("Active capability source integrity check failed.")
        version_two = capability.verification_contract == "nina.task.priority.v2"
        if version_two:
            from nina.sps.layers.verification.modules.sandbox_validation.importance_module import ImportanceModule

            module = ImportanceModule(source)
        else:
            module = PriorityModule(source)
        preferences = dict(preferences or {})

        def prioritize():
            now = datetime.now().strftime(FORMAT)
            result = []
            for row in self._list():
                category = module.classify(row["due"], bool(row["done"]), now)
                entry = {**row, "priority": category}
                if version_two:
                    from nina.sps.layers.experience.modules.feedback_evidence import task_reference

                    entry["importance"] = module.importance(
                        bool(preferences.get(task_reference(row["id"]), False))
                    )
                result.append(entry)
            order = {"due": 0, "scheduled": 1, "undated": 2, "completed": 3}
            return sorted(result, key=lambda row: (
                order[row["priority"]],
                row["priority"] == "completed" or row.get("importance") != "high",
                row["due"], row["id"],
            ))

        self.registry.set_priority(capability)
        self._handlers["task.prioritize"] = prioritize
