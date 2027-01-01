"""Reviewed single-file edits. Compare original bytes before apply or rollback."""

import base64
import difflib
import json
import os
import re
import tempfile
from pathlib import Path

from nina.sps.layers.verification.modules.validation.python_source import github_url


def local_file(url):
    path = Path(url.toLocalFile())
    if (
        not url.isLocalFile()
        or url.host()
        or path.is_symlink()
        or not path.is_absolute()
        or path.suffix.lower() != ".py"
        or not path.is_file()
        or path.stat().st_size > 32000
    ):
        raise ValueError("Choose a local Python file up to 32 KB.")
    return path, path.read_bytes().decode("utf-8")


def diff(old, new):
    return "".join(
        line if line.endswith("\n") else line+"\n\\ No newline at end of file\n"
        for line in difflib.unified_diff(
            old.splitlines(True), new.splitlines(True), fromfile="original", tofile="candidate"
        )
    )


def replace_file(path, before, after):
    if path.is_symlink() or path.read_bytes() != before.encode():
        raise ValueError("File changed outside Nina. Reopen and review.")
    fd, tmp = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as out:
            out.write(after.encode())
        os.chmod(tmp, path.stat().st_mode & 0o777)
        if path.is_symlink() or path.read_bytes() != before.encode():
            raise ValueError("File changed during review.")
        os.replace(tmp, path)
    finally:
        Path(tmp).unlink(missing_ok=True)


def endpoint(repo, path):
    github_url(repo, "Code")
    if not re.fullmatch(r"[a-zA-Z0-9_.\-/]+[.]py", path) or any(
        s in {"", ".", "..", ".git"} for s in path.split("/")
    ):
        raise ValueError("Enter a relative Python path.")
    return f"repos/{repo}/contents/{path}"


def github_change(raw, candidate):
    item = json.loads(raw)
    if (
        not isinstance(item, dict)
        or item.get("type") != "file"
        or item.get("encoding") != "base64"
        or not re.fullmatch("[a-f0-9]{40}", str(item.get("sha", "")))
    ):
        raise ValueError("Cannot verify remote file.")
    old = base64.b64decode(item.get("content", "")).decode("utf8")
    if not old or len(old) > 32000 or old == candidate:
        raise ValueError("No changes, empty source or remote file too large.")
    return diff(old, candidate), json.dumps(
        {
            "branch": "main",
            "sha": item["sha"],
            "message": "Apply reviewed Nina edit",
            "content": base64.b64encode(candidate.encode()).decode(),
        }
    ).encode()
