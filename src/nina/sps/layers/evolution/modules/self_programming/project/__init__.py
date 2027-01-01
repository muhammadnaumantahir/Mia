"""Explicit Python project snapshots, package layout and safe revision validation."""

import json
import os
import re
import sys
from pathlib import Path, PurePosixPath

from nina.sps.layers.evolution.modules.self_programming.cycle import check

MAX_FILES = 96
MAX_BYTES = 256 * 1024
MAX_FILE = 32 * 1024
MAX_DIRS = 256
IDENTIFIER = re.compile(r"[a-zA-Z_][a-zA-Z_0-9]*\Z")
IGNORED = {"__pycache__", "venv", "env", "node_modules", "build", "dist", "site-packages"}


def safe_part(part):
    stem = part.upper()
    return (
        bool(IDENTIFIER.fullmatch(part))
        and stem not in {"CON", "PRN", "AUX", "NUL"}
        and not re.fullmatch(r"(COM|LPT)[0-9]", stem)
    )


def safe_name(name):
    if not isinstance(name, str) or not name.endswith(".py") or len(name) > 220:
        return False
    pieces = name.split("/")
    return (
        len(pieces) <= 12
        and all(safe_part(piece) for piece in pieces[:-1])
        and safe_part(pieces[-1][:-3])
        and all(piece.casefold() not in IGNORED for piece in pieces[:-1])
    )


def linked(path):
    return path.is_symlink() or getattr(path, "is_junction", lambda: False)()


def checked_path(root, name):
    """Resolve only through regular directories. Never follow a project symlink/junction."""
    if not safe_name(name):
        raise ValueError("Unsafe Python project path.")
    if linked(root) or not root.is_dir():
        raise ValueError("Project folder changed.")
    target = root
    for part in name.split("/")[:-1]:
        target = target / part
        if linked(target) or not target.is_dir():
            raise ValueError("Module parent must be an existing regular project directory.")
    target = target / name.rsplit("/", 1)[-1]
    if linked(target):
        raise ValueError("Linked modules are not supported.")
    return target


def discover_test(name):
    basename = PurePosixPath(name).name.casefold()
    return basename.startswith("test_") or basename.endswith("_test.py")


def is_test(name):
    pieces = name.casefold().split("/")
    return (
        discover_test(name)
        or pieces[-1] == "conftest.py"
        or any(p in {"test", "tests"} for p in pieces[:-1])
    )


def module_layout(files):
    """Build import names for a regular project or src-layout project."""
    src_layout = "src/__init__.py" not in files and any(k.startswith("src/") for k in files)
    modules = {}
    namespaces = set()
    tests = []
    names_seen = {}
    for name, code in sorted(files.items()):
        if not safe_name(name):
            raise ValueError("Invalid module path: " + name)
        parts = name[:-3].split("/")
        if src_layout and parts[0] == "src":
            parts.pop(0)
        package = parts[-1] == "__init__"
        if package:
            parts.pop()
        # A root __init__.py is not importable without the parent folder.
        if not parts:
            if code.strip():
                raise ValueError("Choose the parent folder of a root Python package.")
            continue
        key = ".".join(parts)
        folded = key.casefold()
        if folded in names_seen:
            raise ValueError("Ambiguous Python import: " + key)
        if parts[0] in sys.stdlib_module_names:
            raise ValueError("Project module shadows a standard-library module: " + key)
        names_seen[folded] = name
        modules[key] = {"path": name, "source": code, "package": package}
        namespaces.update(".".join(parts[:i]) for i in range(1, len(parts)))
        if discover_test(name):
            tests.append(key)
    for ns in namespaces:
        if ns in modules and not modules[ns]["package"]:
            raise ValueError("Module conflicts with a package directory: " + ns)
        if ns.casefold() in names_seen and ns not in modules:
            raise ValueError("Ambiguous package casing: " + ns)
    return {"modules": modules, "namespaces": sorted(namespaces - modules.keys()), "tests": tests}


def validate_snapshot(files):
    if len(files) > MAX_FILES or sum(len(v.encode()) for v in files.values()) > MAX_BYTES:
        raise ValueError("Choose a project of at most 96 Python files and 256 KiB.")
    paths = {}
    for name, code in files.items():
        if not safe_name(name) or len(code.encode()) > MAX_FILE:
            raise ValueError("Each Python file must have a safe path and be at most 32 KiB.")
        parts = name.split("/")
        for i in range(1, len(parts) + 1):
            piece = "/".join(parts[:i])
            old = paths.setdefault(piece.casefold(), piece)
            if old != piece:
                raise ValueError("Project paths must have unique casing on Windows and Linux.")
    if not any(discover_test(k) for k in files) or not any(not is_test(k) for k in files):
        raise ValueError("Include Python modules and separate unittest test_*.py files.")
    module_layout(files)


def walk_error(error):
    raise error


def snapshot(root):
    root = Path(root)
    if linked(root) or not root.is_dir():
        raise ValueError("Choose a regular project folder.")
    files, total, visited = {}, 0, 0
    for folder, dirs, names in os.walk(root, followlinks=False, onerror=walk_error):
        visited += 1
        if visited > MAX_DIRS:
            raise ValueError("Too many project directories. Choose a smaller workspace.")
        here = Path(folder)
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d.casefold() not in IGNORED)
        if any(linked(here / d) for d in dirs):
            raise ValueError("Linked project directories are not supported.")
        for name in sorted(names):
            if not name.lower().endswith(".py"):
                continue
            item = here / name
            relative = item.relative_to(root).as_posix()
            if not safe_name(relative) or linked(item) or not item.is_file():
                raise ValueError("Use regular Python modules with importable paths.")
            if item.stat().st_nlink != 1:
                raise ValueError("Hard-linked modules are not supported.")
            size = item.stat().st_size
            if size > MAX_FILE or total + size > MAX_BYTES or len(files) >= MAX_FILES:
                raise ValueError("Project limit: 96 files, 256 KiB total, 32 KiB per file.")
            raw = item.read_bytes()
            total += len(raw)
            files[relative] = raw.decode("utf-8")
    validate_snapshot(files)
    return files


def validate_files(original, response, scope=None):
    response = response.strip()
    fenced = re.fullmatch(r"```(?:json)?\s*\n(.*?)\n```", response, re.S)
    if fenced:
        response = fenced[1]

    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Duplicate proposal path: " + key)
            result[key] = value
        return result

    changes = json.loads(response, object_pairs_hook=unique)
    if not isinstance(changes, dict) or not changes:
        raise ValueError("Return a nonempty JSON object of changed Python files.")
    result = dict(original)
    allowed = set(scope) if scope is not None else {k for k in original if not is_test(k)}
    directories = {str(PurePosixPath(k).parent) for k in original}
    editable_dirs = {str(PurePosixPath(k).parent) for k in allowed}
    for name, code in changes.items():
        if not safe_name(name) or is_test(name) or not isinstance(code, str):
            raise ValueError("Only regular non-test Python module changes are allowed.")
        if name in original and name not in allowed:
            raise ValueError("Module is outside the editable scope: " + name)
        if name not in original:
            directory = str(PurePosixPath(name).parent)
            if directory not in directories or directory not in editable_dirs:
                raise ValueError("New modules must be in an existing editable source directory.")
        if not code.strip():
            raise ValueError("Empty module changes are not allowed.")
        if name in original:
            if code == original[name]:
                continue
            check(original[name], code)
            if "\r\n" in original[name]:
                code = code.replace("\r\n", "\n").replace("\n", "\r\n")
        else:
            compile(code, name, "exec", dont_inherit=True)
        result[name] = code
    if result == original:
        raise ValueError("No candidate changes.")
    validate_snapshot(result)
    return result


def instructions(original, previous, goal, feedback, scope=None):
    from .scope import context

    return context(original, previous, goal, feedback, scope)
