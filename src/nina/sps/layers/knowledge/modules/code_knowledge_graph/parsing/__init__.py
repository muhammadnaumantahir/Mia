"""Read Python syntax without importing or executing indexed code."""

import ast
from importlib.util import resolve_name


def declared_symbols(tree: ast.Module) -> tuple[str, ...]:
    symbols: set[str] = set()
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            symbols.add(node.name)
        if isinstance(node, ast.ClassDef):
            for member in node.body:
                if isinstance(member, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    symbols.add(f"{node.name}.{member.name}")
    return tuple(sorted(symbols))


def local_imports(tree: ast.Module, package: str, module_names: set[str]) -> set[str]:
    dependencies: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            dependencies.update(alias.name for alias in node.names if alias.name in module_names)
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if node.level:
                try:
                    base = resolve_name("." * node.level + base, package)
                except ImportError:
                    continue
            for alias in node.names:
                target = f"{base}.{alias.name}"
                if target in module_names:
                    dependencies.add(target)
                elif base in module_names:
                    dependencies.add(base)
    return dependencies
