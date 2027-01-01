"""Stable executable capability contracts, independent of the UI."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Capability:
    capability_id: str
    intent: str
    owner: str
    inputs: tuple[str, ...]
    output: str
    source_path: str
    source_sha256: str
    verification_contract: str
    revision_id: str
    origin: str = "baseline"
    lifecycle: str = "active"
    version: int = 1
    parent_revision_id: str | None = None
