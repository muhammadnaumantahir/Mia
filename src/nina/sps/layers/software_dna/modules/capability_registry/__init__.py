"""Authoritative read-only baseline task capability registry."""

import hashlib
import json
from dataclasses import asdict
from pathlib import Path
from types import MappingProxyType

from nina.sps.layers.software_dna.modules.capability_model import Capability

AGENDA = "sps/layers/cognitive/modules/task_planning/agenda/__init__.py"
OWNER = "L3.task_planning.agenda"
CONTRACT = "nina.task.baseline.v1"
_TASK_CONTRACTS = (
    ("task.create", "Persist a task", ("title", "due"), "none"),
    ("task.edit", "Edit a persisted task", ("key", "title", "due"), "none"),
    ("task.list", "List persisted tasks", (), "task rows"),
    ("task.reminder", "Find the next outstanding due reminder", ("now",), "task row or empty"),
    ("task.snooze", "Snooze an outstanding reminder", ("key", "now"), "none"),
    ("task.complete", "Complete a task", ("key",), "none"),
    ("task.reopen", "Reopen a task", ("key",), "none"),
    ("task.dismiss", "Acknowledge a reminder", ("key",), "none"),
    ("task.remove", "Remove a task", ("key",), "none"),
)


class TaskCapabilityRegistry:
    """Only the named executable operations are active; no discovery by filename."""

    def __init__(self):
        root = Path(__file__).resolve().parents[5]
        source_hash = hashlib.sha256((root / AGENDA).read_bytes()).hexdigest()
        capabilities = {}
        for key, intent, inputs, output in _TASK_CONTRACTS:
            contract = (key, intent, OWNER, inputs, output, source_hash, CONTRACT)
            revision = hashlib.sha256(json.dumps(contract).encode()).hexdigest()
            capabilities[key] = Capability(
                key, intent, OWNER, inputs, output, AGENDA, source_hash, CONTRACT, revision
            )
        self._baseline = MappingProxyType(capabilities)
        self._priority = None

    def resolve(self, capability_id: str) -> Capability | None:
        if capability_id == "task.prioritize":
            return self._priority
        return self._baseline.get(capability_id)

    def active(self) -> tuple[Capability, ...]:
        return tuple(self._baseline.values()) + ((self._priority,) if self._priority else ())

    def export(self) -> list[dict]:
        return [asdict(capability) for capability in self.active()]

    def set_priority(self, capability: Capability | None):
        """Called only by the trusted lifecycle controller, never candidate code."""
        if capability is not None and (
            capability.capability_id != "task.prioritize"
            or capability.origin != "generated" or capability.lifecycle != "active"
        ):
            raise ValueError("Invalid generated capability identity.")
        self._priority = capability
