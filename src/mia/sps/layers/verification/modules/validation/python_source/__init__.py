"""Read-only Python diagnostics with no imports or execution of selected code."""

import ast
import re


def inspect_source(source):
    if not source.strip() or len(source) > 32000:
        return "Choose a non-empty Python file up to 32 KB."
    try:
        tree = ast.parse(source)
        compile(tree, "<preview>", "exec", dont_inherit=True)
    except SyntaxError as error:
        return f"Line {error.lineno}, column {error.offset or 1} · {error.msg}"
    except (ValueError, RecursionError, OverflowError):
        return "Unable to parse this source safely."
    functions = []
    findings = []
    tests = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            functions.append(f"{node.name} · line {node.lineno}")
            if node.name.startswith("test_"):
                tests.append(node.name)
            if any(
                isinstance(arg, (ast.Dict, ast.List, ast.Set))
                for arg in (*node.args.defaults, *node.args.kw_defaults)
            ):
                findings.append(f"Line {node.lineno} · Mutable default argument may retain state.")
        if isinstance(node, ast.ExceptHandler) and node.type is None:
            findings.append(f"Line {node.lineno} · Bare except catches process interrupts too.")
    return "\n".join(
        [
            "Syntax OK. No code executed.",
            f"{len(functions)} functions · {len(tests)} test candidates",
            *findings[:20],
            *functions[:40],
        ]
    )


def github_url(repo, view):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_.-]{1,100}", repo) or repo.split(
        "/"
    )[1] in {".", ".."}:
        raise ValueError("Enter owner/repository.")
    paths = {"Code": "", "Issues": "/issues", "Pull requests": "/pulls", "Actions": "/actions"}
    if view not in paths:
        raise ValueError("Choose a GitHub view.")
    return "https://github.com/" + repo + paths[view]

