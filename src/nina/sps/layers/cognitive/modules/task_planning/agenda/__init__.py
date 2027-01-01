"""Local tasks, completion state and persistent reminder acknowledgements."""

import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from uuid import uuid4

FORMAT = "%Y-%m-%d %H:%M"


class Agenda:
    def __init__(self, folder):
        db = ":memory:"
        if folder:
            Path(folder).mkdir(exist_ok=True, parents=True)
            db = Path(folder) / "agenda.sqlite3"
        self.db = sqlite3.connect(db)
        self.db.row_factory = sqlite3.Row
        self.db.execute("""CREATE TABLE IF NOT EXISTS tasks (
            id TEXT PRIMARY KEY, title TEXT NOT NULL, due TEXT NOT NULL,
            done INTEGER NOT NULL DEFAULT 0, acknowledged INTEGER NOT NULL DEFAULT 0)""")

    @staticmethod
    def validate(title, due):
        title = title.strip()
        due = due.strip()
        if not 0 < len(title) <= 250 or not title.isprintable():
            raise ValueError("Enter a single line of up to 250 characters.")
        if due:
            try:
                due = datetime.strptime(due, FORMAT).strftime(FORMAT)
            except ValueError:
                raise ValueError("Enter a local date and time like 2027-01-31 14:30.") from None
        return title, due

    def add(self, title, due):
        title, due = self.validate(title, due)
        with self.db:
            if self.db.execute(
                "SELECT 1 FROM tasks WHERE title=? AND due=? AND done=0", (title, due)
            ).fetchone():
                raise ValueError("This task is already on your list.")
            self.db.execute(
                "INSERT INTO tasks(id,title,due) VALUES(?,?,?)", (uuid4().hex, title, due)
            )

    def edit(self, key, title, due):
        title, due = self.validate(title, due)
        with self.db:
            if self.db.execute(
                "SELECT 1 FROM tasks WHERE title=? AND due=? AND done=0 AND id!=?",
                (title, due, key),
            ).fetchone():
                raise ValueError("This task is already on your list.")
            row = self.db.execute("SELECT * FROM tasks WHERE id=?", (key,)).fetchone()
            if not row:
                raise ValueError("Task no longer exists.")
            self.db.execute(
                """UPDATE tasks SET title=?, due=?, acknowledged=CASE WHEN due!=? THEN 0
                   ELSE acknowledged END WHERE id=?""",
                (title, due, due, key),
            )

    def snooze(self, key, now):
        """Move only an outstanding reminder to ten minutes from now."""
        current = now.strftime(FORMAT)
        due = (now + timedelta(minutes=10)).strftime(FORMAT)
        with self.db:
            self.db.execute(
                """UPDATE tasks SET due=? WHERE id=? AND done=0 AND acknowledged=0
                   AND due!='' AND due<=?""",
                (due, key, current),
            )

    def change(self, key, action):
        query = {
            "complete": "UPDATE tasks SET done=1 WHERE id=?",
            "reopen": "UPDATE tasks SET done=0, acknowledged=0 WHERE id=?",
            "dismiss": "UPDATE tasks SET acknowledged=1 WHERE id=?",
            "remove": "DELETE FROM tasks WHERE id=?",
        }
        with self.db:
            self.db.execute(query[action], (key,))

    def rows(self, *, batch_size=64):
        cursor = self.db.execute("SELECT * FROM tasks ORDER BY done, due='', due, title")
        rows = []
        while batch := cursor.fetchmany(batch_size):
            rows.extend(dict(row) for row in batch)
        return rows

    def next_alert(self, now):
        row = self.db.execute(
            """SELECT * FROM tasks WHERE done=0 AND acknowledged=0 AND due!=''
                              AND due<=? ORDER BY due,id LIMIT 1""",
            (now.strftime(FORMAT),),
        ).fetchone()
        return dict(row) if row else {}
