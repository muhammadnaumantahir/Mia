"""Build a deterministic graph of a selected, local Python package."""

import ast
import os
import tokenize
from pathlib import Path

from ..models import CodeGraph, DependencyEdge, IndexIssue, ModuleNode
from ..parsing import declared_symbols, local_imports


def _package_sources(root: Path):
    for path, dirs, files in os.walk(root, followlinks=False):
        folder = Path(path)
        dirs[:] = sorted(
            d
            for d in dirs
            if d.isidentifier()
            and not d.startswith(".")
            and d != "__pycache__"
            and not (folder / d).is_symlink()
        )
        for filename in sorted(files):
            file = folder / filename
            if file.suffix == ".py" and file.stem.isidentifier() and not file.is_symlink():
                if file.is_file():
                    yield file


def index_python_package(root: Path) -> CodeGraph:
    """Index internal Python imports and declarations, without loading the package."""
    if root.is_symlink() or not root.is_dir() or not root.name.isidentifier():
        raise ValueError("Select a local Python package directory with an identifier name.")
    parsed: dict[str, tuple[ModuleNode, str, ast.Module]] = {}
    issues: list[IndexIssue] = []
    for path in _package_sources(root):
        relative = path.relative_to(root)
        is_package = path.name == "__init__.py"
        parts = relative.parts[:-1] if is_package else relative.with_suffix("").parts
        name = ".".join((root.name, *parts))
        package = name if is_package else name.rpartition(".")[0]
        try:
            with tokenize.open(path) as source:
                tree = ast.parse(source.read(), filename=relative.as_posix())
        except (SyntaxError, UnicodeError, OSError, LookupError) as error:
            issues.append(IndexIssue(relative.as_posix(), type(error).__name__))
            continue
        if name in parsed:
            issues.append(IndexIssue(relative.as_posix(), "DuplicateModule"))
            continue
        node = ModuleNode(name, relative.as_posix(), declared_symbols(tree))
        parsed[name] = node, package, tree

    modules = set(parsed)
    edges = {
        DependencyEdge(name, target)
        for name, (_, package, tree) in parsed.items()
        for target in local_imports(tree, package, modules)
        if target != name
    }
    return CodeGraph(
        tuple(parsed[name][0] for name in sorted(parsed)),
        tuple(sorted(edges)),
        tuple(sorted(issues, key=lambda issue: issue.path)),
    )
