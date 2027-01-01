"""Compare retained snapshots by actual code, declarations and dependencies."""

import ast
import difflib


def _classify(before, after):
    return {
        key: "added" if key not in before else "removed" if key not in after
        else "modified" if before[key] != after[key] else "unchanged"
        for key in sorted(before.keys() | after.keys())
    }


def _symbols(snapshot):
    result = {}
    for module in snapshot["graph"]["modules"]:
        tree = ast.parse(snapshot["source"][module["path"]]["text"])
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                result[f'{module["name"]}:{node.name}'] = ast.dump(node)
            if isinstance(node, ast.ClassDef):
                for child in node.body:
                    if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        result[f'{module["name"]}:{node.name}.{child.name}'] = ast.dump(child)
    return result


def _components(snapshot):
    result = {}
    def walk(row, path):
        result[path] = [child["key"] for child in row["subcomponents"]]
        for child in row["subcomponents"]:
            walk(child, path + "." + child["key"])
    for layer in snapshot["manifest"]:
        walk(layer, layer["layer_id"])
    return result


def compare_snapshots(before, after):
    old = before["source"]
    new = after["source"]
    files = _classify({k: v["sha256"] for k, v in old.items()},
                      {k: v["sha256"] for k, v in new.items()})
    old_modules = {r["name"]: r for r in before["graph"]["modules"]}
    new_modules = {r["name"]: r for r in after["graph"]["modules"]}
    modules = _classify(old_modules, new_modules)
    for name, status in modules.items():
        if status == "unchanged" and files.get(new_modules[name]["path"]) == "modified":
            modules[name] = "modified"
    old_symbols, new_symbols = _symbols(before), _symbols(after)
    old_edges = {f'{e["source"]} → {e["target"]}': "" for e in before["graph"]["dependencies"]}
    new_edges = {f'{e["source"]} → {e["target"]}': "" for e in after["graph"]["dependencies"]}
    return {
        "before": before["snapshot_id"], "after": after["snapshot_id"],
        "files": files, "modules": modules, "symbols": _classify(old_symbols, new_symbols),
        "components": _classify(_components(before), _components(after)),
        "dependencies": _classify(old_edges, new_edges),
    }


def source_diff(before, after, path):
    if path not in before["source"] and path not in after["source"]:
        raise ValueError("Select a known snapshot source file.")
    old = before["source"].get(path, {}).get("text", "")
    new = after["source"].get(path, {}).get("text", "")
    return "".join(difflib.unified_diff(
        old.splitlines(keepends=True), new.splitlines(keepends=True),
        fromfile="before/" + path, tofile="after/" + path,
    ))
