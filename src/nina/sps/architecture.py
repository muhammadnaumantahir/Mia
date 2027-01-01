"""Authoritative component hierarchy for Nina's ten SPS layers."""

from dataclasses import dataclass

SPS_ARCHITECTURE_VERSION = "1.2.0"


@dataclass(frozen=True, slots=True)
class ComponentDefinition:
    """Named package owned by a layer or another sub-component."""

    key: str
    subcomponents: tuple["ComponentDefinition", ...] = ()


@dataclass(frozen=True, slots=True)
class LayerDefinition:
    """Stable identity, responsibility, and owned packages of one layer."""

    layer_id: str
    name: str
    responsibility: str
    key: str
    subcomponents: tuple[ComponentDefinition, ...]


def _components_flat(*keys):
    return tuple(ComponentDefinition(key) for key in keys)


def _components(*keys: str) -> tuple[ComponentDefinition, ...]:
    branches = {
        "project_knowledge": _components_flat("index", "semantic"),
        "self_programming": (*_components_flat("proposals", "cycle"), *_nested("project", "scope")),
        "sandbox_validation": _components_flat("comparison", "project"),
        "rollback_controls": _components_flat("checkpoints", "project_journal"),
        "task_planning": _nested("agenda","exchange"),
        "validation": _nested("python_source"),
        "snapshot_management": _nested("vision","documents"),
        "action_dispatch": _nested("desktop","input"),
        "file_operations": _components_flat("reversible","patch"),
        "test_orchestration": _nested("container"),
        "authorization": _nested("voice"),
        "intent_interpretation": _nested("voice", "wake_phrase"),
        "context_retrieval": (*_nested("personal_memory", "recall"), ComponentDefinition("federated")),
        "configuration_adaptation": _nested("inference", "low_memory"),
        "execution_adapters": _nested("voice", "wake_session"),
    }
    return tuple(ComponentDefinition(key, branches.get(key, ())) for key in keys)


def _nested(*path):
    return (ComponentDefinition(path[0], _nested(*path[1:])),) if path else ()


SPS_LAYERS: tuple[LayerDefinition, ...] = (
    LayerDefinition(
        "L1",
        "Software DNA",
        "System identity, invariants and capability contracts.",
        "software_dna",
        _components(
            "system_identity",
            "invariants",
            "module_discovery",
            "capability_model",
            "capability_registry",
        ),
    ),
    LayerDefinition(
        "L2",
        "Governance",
        "Risk, policy, authorization, approval and rollback gates.",
        "governance",
        _components(
            "policy_management",
            "risk_assessment",
            "authorization",
            "approval_gates",
            "rollback_controls",
        ),
    ),
    LayerDefinition(
        "L3",
        "Cognitive",
        "Interprets intent, reasons and plans through the Brain boundary.",
        "cognitive",
        _components("intent_interpretation", "reasoning", "task_planning", "brain_integration"),
    ),
    LayerDefinition(
        "L4",
        "Knowledge",
        "Project facts, code relationships, snapshots and validation knowledge.",
        "knowledge",
        (
            *_components(
                "project_knowledge",
                "context_retrieval",
                "snapshot_management",
                "validation_knowledge",
            ),
            ComponentDefinition(
                "code_knowledge_graph",
                _components(
                    "parsing",
                    "indexing",
                    "storage",
                    "relationships",
                    "queries",
                ),
            ),
        ),
    ),
    LayerDefinition(
        "L5",
        "Experience",
        "Execution outcomes, traces, disagreements and feedback evidence.",
        "experience",
        _components(
            "execution_outcomes", "execution_traces", "disagreement_records", "feedback_evidence"
        ),
    ),
    LayerDefinition(
        "L6",
        "Meta-Learning",
        "Evaluates capability evidence and selects learning strategies.",
        "meta_learning",
        _components(
            "capability_evaluation", "evidence_analysis", "strategy_selection", "learning_records"
        ),
    ),
    LayerDefinition(
        "L7",
        "Adaptation",
        "Adjusts existing behavior without adding new executable logic.",
        "adaptation",
        _components("configuration_adaptation", "environment_adaptation", "behavior_adjustment"),
    ),
    LayerDefinition(
        "L8",
        "Evolution",
        "Proposes, creates and improves governed, versioned capabilities.",
        "evolution",
        _components(
            "growth_decision",
            "capability_creation",
            "capability_composition",
            "capability_improvement",
            "self_programming",
        ),
    ),
    LayerDefinition(
        "L9",
        "Verification",
        "Checks behavior, sandbox policy and quality of evidence.",
        "verification",
        _components("validation", "sandbox_validation", "test_orchestration", "evidence_quality"),
    ),
    LayerDefinition(
        "L10",
        "Execution",
        "Dispatches authorized actions and delivers results.",
        "execution",
        _components(
            "action_dispatch",
            "execution_adapters",
            "file_operations",
            "process_control",
            "result_delivery",
        ),
    ),
)


def get_layer(layer_id: str) -> LayerDefinition:
    """Return a canonical layer by ID (case-insensitive), or raise KeyError."""
    normalized_id = layer_id.strip().upper()
    for layer in SPS_LAYERS:
        if layer.layer_id == normalized_id:
            return layer
    raise KeyError(f"Unknown SPS layer: {layer_id!r}")


__all__ = [
    "ComponentDefinition",
    "LayerDefinition",
    "SPS_ARCHITECTURE_VERSION",
    "SPS_LAYERS",
    "get_layer",
]
