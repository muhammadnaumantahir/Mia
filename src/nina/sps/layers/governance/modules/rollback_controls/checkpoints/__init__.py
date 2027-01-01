"""Durable, content-checked rollback receipts for explicitly approved local edits."""

import hashlib
import sqlite3
from pathlib import Path

from nina.sps.layers.execution.modules.file_operations.patch import replace_file


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


class Ledger:
    def __init__(self, folder):
        db = ":memory:"
        if folder:
            Path(folder).mkdir(parents=True, exist_ok=True)
            db = Path(folder) / "evolution.sqlite3"
        self.db = sqlite3.connect(db)
        self.db.execute("""CREATE TABLE IF NOT EXISTS changes (
            id INTEGER PRIMARY KEY, path TEXT, original TEXT, candidate_hash TEXT,
            evidence TEXT, status TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP)""")

    def commit(self, path, before, after, report):
        with self.db:
            key = self.db.execute(
                "INSERT INTO changes(path,original,candidate_hash,evidence,status) VALUES (?,?,?,?,?)",
                (str(path), before, digest(after), report, "prepared"),
            ).lastrowid
        try:
            replace_file(path, before, after)
        except (OSError, ValueError):
            # Only an interrupted process should leave a prepared recovery record.
            with self.db:
                self.db.execute("DELETE FROM changes WHERE id=?", (key,))
            raise
        with self.db:
            self.db.execute("UPDATE changes SET status='applied' WHERE id=?", (key,))

    def checkpoint(self, path, current):
        return self.db.execute(
            """SELECT id,original,evidence FROM changes
            WHERE path=? AND candidate_hash=? AND status IN ('applied','prepared')
            ORDER BY id DESC LIMIT 1""",
            (str(path), digest(current)),
        ).fetchone()

    def undo(self, path, current, key):
        row = self.checkpoint(path, current)
        if not row or row[0] != key:
            raise ValueError("Checkpoint no longer matches.")
        replace_file(path, current, row[1])
        with self.db:
            self.db.execute("UPDATE changes SET status='reverted' WHERE id=?", (key,))
        return row[1]
