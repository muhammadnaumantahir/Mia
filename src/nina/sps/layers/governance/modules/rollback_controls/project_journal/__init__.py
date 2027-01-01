"""Durable, reviewed multi-file changes with recovery of interrupted writes."""

import json
import os
import sqlite3
import tempfile
from contextlib import contextmanager
from pathlib import Path

from nina.sps.layers.evolution.modules.self_programming.project import (
    checked_path,
    snapshot,
    validate_files,
)
from nina.sps.layers.execution.modules.file_operations.patch import replace_file


class Journal:
    def __init__(self, folder):
        if folder:
            Path(folder).mkdir(parents=True, exist_ok=True)
        self.lock_path = Path(folder) / "project_evolution.lock" if folder else None
        self.db = sqlite3.connect(
            Path(folder) / "project_evolution.sqlite3" if folder else ":memory:"
        )
        self.db.execute("""CREATE TABLE IF NOT EXISTS revisions (
            id INTEGER PRIMARY KEY, root TEXT, before TEXT, after TEXT,
            report TEXT, status TEXT, created TEXT NOT NULL DEFAULT '')""")
        with self.db:
            columns = {row[1] for row in self.db.execute("PRAGMA table_info(revisions)")}
            if "created" not in columns:
                self.db.execute("ALTER TABLE revisions ADD COLUMN created TEXT NOT NULL DEFAULT ''")

    @contextmanager
    def operation(self):
        """Reserve project writes across Nina processes using an OS-released lock."""
        if self.lock_path is None:
            yield
            return
        with self.lock_path.open("a+b") as stream:
            if os.name == "nt":
                import msvcrt

                if stream.seek(0, 2) == 0:
                    stream.write(b"0")
                    stream.flush()
                stream.seek(0)
                try:
                    msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
                except OSError as error:
                    raise ValueError(
                        "Another Nina process is using project recovery storage."
                    ) from error
                try:
                    yield
                finally:
                    stream.seek(0)
                    msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl

                try:
                    fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except OSError as error:
                    raise ValueError(
                        "Another Nina process is using project recovery storage."
                    ) from error
                try:
                    yield
                finally:
                    fcntl.flock(stream, fcntl.LOCK_UN)

    def history(self, root):
        rows = self.db.execute(
            """SELECT id,before,after,status,created FROM revisions
               WHERE root=? ORDER BY id DESC LIMIT 20""",
            (str(root),),
        )
        result = []
        for key, original, candidate, status, created in rows:
            before, after = json.loads(original), json.loads(candidate)
            result.append(
                dict(
                    id=key,
                    status=status,
                    created=created or "Date unavailable",
                    beforeFiles=len(before),
                    afterFiles=len(after),
                    beforeBytes=sum(len(v.encode()) for v in before.values()),
                    afterBytes=sum(len(v.encode()) for v in after.values()),
                    paths=sorted(
                        k for k in before.keys() | after.keys() if before.get(k) != after.get(k)
                    ),
                )
            )
        return result

    def report(self, root, key):
        row = self.db.execute(
            "SELECT report,status,created FROM revisions WHERE root=? AND id=?", (str(root), key)
        ).fetchone()
        return (
            None
            if row is None
            else f"Revision {key} · {row[1]} · {row[2] or 'Date unavailable'} UTC\n{row[0]}"
        )

    @staticmethod
    def transform(root, current, target):
        if snapshot(root) != current:
            raise ValueError("Project changed. Reload and review again.")
        for name in sorted(current.keys() | target.keys()):
            old, new = current.get(name), target.get(name)
            if old == new:
                continue
            path = checked_path(root, name)
            if old is None:
                # Exclusive creation blocks an unexpected existing file.
                fd, temp = tempfile.mkstemp(dir=path.parent, suffix=".stage")
                try:
                    with os.fdopen(fd, "wb") as fh:
                        fh.write(new.encode())
                        fh.flush()
                        os.fsync(fh.fileno())
                    if os.name == "nt":
                        # Windows rename refuses to overwrite a destination.
                        os.rename(temp, path)
                    else:
                        os.link(temp, path)
                finally:
                    Path(temp).unlink(missing_ok=True)
            elif new is None:
                if path.is_symlink() or path.read_bytes() != old.encode():
                    raise ValueError("File changed during recovery.")
                path.unlink()
            else:
                replace_file(path, old, new)
        if snapshot(root) != target:
            raise ValueError("Project changed during write. Review recovery.")

    def latest(self, root):
        row = self.db.execute(
            """SELECT id,before,after,report,status FROM revisions
            WHERE root=? AND status IN ('prepared','applied','restoring')
            ORDER BY id DESC LIMIT 1""",
            (str(root),),
        ).fetchone()
        if row:
            return row[0], json.loads(row[1]), json.loads(row[2]), row[3], row[4]
        return None

    def apply(self, root, before, after, report, scope=None):
        with self.operation():
            return self._apply(root, before, after, report, scope)

    def _apply(self, root, before, after, report, scope=None):
        # Revalidate the reviewed artifact at the persistence boundary.
        changed = {name: code for name, code in after.items() if before.get(name) != code}
        if validate_files(before, json.dumps(changed), scope) != after:
            raise ValueError("Revision does not preserve all original files.")
        if snapshot(root) != before:
            raise ValueError("Project changed. Reload and review again.")
        row = self.latest(root)
        if row and row[4] != "applied":
            raise ValueError("Review interrupted revision recovery first.")
        with self.db:
            key = self.db.execute(
                "INSERT INTO revisions(root,before,after,report,status,created) VALUES (?,?,?,?,?,CURRENT_TIMESTAMP)",
                (str(root), json.dumps(before), json.dumps(after), report, "prepared"),
            ).lastrowid
        # A failure leaves a durable prepared record. Recovery needs separate review.
        self.transform(root, before, after)
        with self.db:
            self.db.execute("UPDATE revisions SET status='applied' WHERE id=?", (key,))

    def review(self, root):
        with self.operation():
            return self._review(root)

    def _review(self, root):
        row = self.latest(root)
        if not row:
            return None
        key, before, after, report, status = row
        current = snapshot(root)
        if status == "applied" and current != after:
            raise ValueError("Project has external changes. Rollback blocked.")
        if status != "applied":
            if any(
                current.get(k) not in (before.get(k), after.get(k))
                for k in current.keys() | before.keys() | after.keys()
            ):
                raise ValueError("External changes prevent automatic recovery.")
        return key, current, before, report

    def undo(self, root, key, current, target):
        with self.operation():
            return self._undo(root, key, current, target)

    def _undo(self, root, key, current, target):
        row = self._review(root)
        if not row or row[:3] != (key, current, target):
            raise ValueError("Recovery state changed. Review again.")
        with self.db:
            self.db.execute("UPDATE revisions SET status='restoring' WHERE id=?", (key,))
        self.transform(root, current, target)
        with self.db:
            self.db.execute("UPDATE revisions SET status='reverted' WHERE id=?", (key,))
