"""Serializable evidence from a static code scan, with package-relative paths only."""

from dataclasses import asdict, dataclass


@dataclass(frozen=True, slots=True)
class ModuleNode:
    name: str
    path: str
    symbols: tuple[str, ...]


@dataclass(frozen=True, slots=True, order=True)
class DependencyEdge:
    source: str
    target: str


@dataclass(frozen=True, slots=True)
class IndexIssue:
    path: str
    reason: str


@dataclass(frozen=True, slots=True)
class CodeGraph:
    modules: tuple[ModuleNode, ...]
    dependencies: tuple[DependencyEdge, ...]
    issues: tuple[IndexIssue, ...]

    def to_dict(self) -> dict:
        return {"schema_version": 1, **asdict(self)}
