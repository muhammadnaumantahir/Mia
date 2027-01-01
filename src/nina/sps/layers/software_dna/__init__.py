"""Read-only descriptions of the canonical Software DNA components."""

from dataclasses import dataclass

from .modules.system_identity import IDENTITY


@dataclass(frozen=True, slots=True)
class DNAComponent:
    component_id: str
    title: str
    description: str


DNA_COMPONENTS = (
    DNAComponent(
        "system_identity",
        "System identity",
        f"{IDENTITY.name} is {IDENTITY.purpose}. Created by {IDENTITY.creator}.",
    ),
    DNAComponent(
        "invariants",
        "Invariants",
        "Project rules that apply across model changes. The canonical rules are in AGENTS.md.",
    ),
    DNAComponent(
        "capability_model",
        "Capability contracts",
        "Defines each capability’s purpose, owner, inputs, output and verification contract.",
    ),
    DNAComponent(
        "capability_registry",
        "Capability registry",
        "Records capability IDs, active revisions and lifecycle state for the SPS research scope.",
    ),
    DNAComponent(
        "module_discovery",
        "Module map",
        "The SPS architecture manifest lists components and the layer responsible for each one.",
    ),
)
