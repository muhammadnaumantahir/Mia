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


def source_map():
    from pathlib import Path
    from contextlib import closing
    from ...project_knowledge.index.knowledge_graph import Entity, Relation, KnowledgeGraphMemory

    root=Path(__file__).resolve().parents[6]
    files={}
    for file in root.rglob("*.py"):
        if file.is_symlink() or not file.resolve().is_relative_to(root):
            continue
        parts=file.relative_to(root.parent).with_suffix("").parts
        module=".".join(parts[:-1] if parts[-1]=="__init__" else parts)
        files[module]=file
    names=set(files)
    result=[]
    with closing(KnowledgeGraphMemory(":memory:")) as graph:
        for module in names:
            graph.add_entity(Entity(module,"module",module))
        for module,file in sorted(files.items()):
            tree=ast.parse(file.read_text(encoding="utf-8"))
            package=module if file.name=="__init__.py" else module.rpartition(".")[0]
            symbols=declared_symbols(tree)
            deps=local_imports(tree,package,names)-{module}
            if not symbols and not deps:
                continue
            for target in sorted(deps):
                graph.add_relation(Relation(module,target,"imports"))
            result.append(dict(module=module,symbols=symbols,imports=sorted(deps)))
        for row in result:
            row["usedBy"]=sorted(n.name for n in graph.neighbors(row["module"],direction="in",limit=len(names)))
    return result
