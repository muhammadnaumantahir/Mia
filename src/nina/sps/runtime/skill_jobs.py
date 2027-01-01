"""Local development queue. Worktrees belong to a separate data-only repository."""

import json
import os
import sqlite3
import subprocess
import threading
from pathlib import Path

from nina.sps.layers.evolution.modules.capability_creation.recipes import apply, specification
from nina.sps.layers.verification.modules.validation.recipe_review import review


class Jobs:
    def __init__(self, folder):
        self.root = Path(folder) / "skill-lab"
        self.root.mkdir(parents=True, exist_ok=True)
        self.repo = self.root / "recipes"
        self.lock = threading.RLock()
        self.db = sqlite3.connect(self.root / "jobs.sqlite", check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS jobs(id INTEGER PRIMARY KEY, name TEXT,goal TEXT,
         sample TEXT, expected TEXT, stage TEXT, steps TEXT,tests TEXT, digest TEXT,parent INTEGER);
        CREATE TABLE IF NOT EXISTS active(name TEXT PRIMARY KEY,id INTEGER);
        CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY, job INTEGER, stage TEXT, at TEXT DEFAULT CURRENT_TIMESTAMP);
        """)
        with self.db:
            self.db.execute("UPDATE jobs SET stage='interrupted' WHERE stage='testing'")

    def git(self, folder, *args):
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT="0")
        return subprocess.run(
            [
                "git",
                "-c",
                "core.hooksPath=" + str(self.root / "no-hooks"),
                "-c",
                "user.name=Nina",
                "-c",
                "user.email=nina@localhost",
                "-c",
                "core.autocrlf=false",
                *args,
            ],
            cwd=folder,
            env=env,
            capture_output=True,
            timeout=25,
            check=True,
        )

    def event(self, key, stage):
        self.db.execute("UPDATE jobs SET stage=? WHERE id=?", (stage, key))
        self.db.execute("INSERT INTO events(job,stage) VALUES (?,?)", (key, stage))

    def enqueue(self, arg):
        fields = specification(arg)
        with self.lock, self.db:
            cur = self.db.execute(
                "INSERT INTO jobs(name,goal,sample,expected,stage) VALUES(?,?,?,?,'queued')", fields
            )
            self.event(cur.lastrowid, "queued")
            return cur.lastrowid

    def rows(self):
        with self.lock:
            return [
                dict(r, operations=json.loads(r["steps"] or "[]"))
                for r in self.db.execute(
                    "SELECT id,name,stage,goal,steps FROM jobs ORDER BY id DESC LIMIT 40"
                )
            ]

    def next(self):
        with self.lock:
            row = self.db.execute(
                "SELECT * FROM jobs WHERE stage='queued' ORDER BY id LIMIT 1"
            ).fetchone()
            if not row:
                raise ValueError("Queue empty.")
            return dict(row)

    def get(self, key):
        with self.lock:
            row = self.db.execute("SELECT * FROM jobs WHERE id=?", (int(key),)).fetchone()
            if not row:
                raise ValueError("Unknown job.")
            return dict(row)

    def head(self, name):
        with self.lock:
            row = self.db.execute("SELECT id FROM active WHERE name=?", (name,)).fetchone()
            return row[0] if row else None

    def stage(self, key, steps, stop):
        with self.lock, self.db:
            job = self.get(key)
            if job["stage"] != "queued":
                raise ValueError("Job already processed.")
            self.event(key, "testing")
            parent = self.head(job["name"])
            cases = json.loads(self.get(parent)["tests"]) if parent else []
            cases.append([job["sample"], job["expected"]])
        try:
            digest = review(steps, cases)
            if stop.is_set():
                raise ValueError("Cancelled.")
            self.repo.mkdir(exist_ok=True)
            if not (self.repo / ".git").exists():
                self.git(self.repo, "init", "-b", "main")
                self.git(self.repo, "commit", "--allow-empty", "-m", "Initialize isolated recipes")
            folder = self.root / f"job-{key}"
            self.git(self.repo, "worktree", "add", "-b", f"job-{key}", str(folder), "HEAD")
            file = folder / "candidate.json"
            file.write_text(json.dumps(steps), encoding="utf-8")
            if review(json.loads(file.read_text()), cases) != digest or stop.is_set():
                raise ValueError("Candidate changed or cancelled.")
            self.git(folder, "add", "--", "candidate.json")
            self.git(folder, "commit", "-m", f"Review capability {key}")
            with self.lock, self.db:
                if self.get(key)["stage"] != "testing" or stop.is_set():
                    raise ValueError("Job cancelled.")
                self.db.execute(
                    "UPDATE jobs SET steps=?,tests=?,digest=?,parent=? WHERE id=?",
                    (json.dumps(steps), json.dumps(cases), digest, parent, key),
                )
                self.event(key, "review")
            return self.report(key)
        except Exception:
            with self.lock, self.db:
                if self.get(key)["stage"] == "testing":
                    self.event(key, "rejected")
            raise

    def report(self, key):
        job = self.get(key)
        return (
            f"#{job['id']} · {job['name']} · {job['stage']}\nGoal: {job['goal']}\n"
            f"Example: {job['sample']} → {job['expected']}\nPlan: {job['steps'] or 'pending'}\n"
            f"Dependencies: built-in text operations only\n"
            f"Reviewed examples: {len(json.loads(job['tests'] or '[]'))} · {job['digest'] or 'unverified'}"
        )

    def activate(self, key, expected):
        with self.lock, self.db:
            row = self.get(key)
            if row["stage"] != "review" or self.head(row["name"]) != row["parent"]:
                raise ValueError("Stale job. Build again.")
            path = self.root / f"job-{row['id']}" / "candidate.json"
            steps = json.loads(path.read_text())
            if (
                row["digest"] != expected
                or json.loads(row["steps"]) != steps
                or review(steps, json.loads(row["tests"])) != expected
            ):
                raise ValueError("Review changed.")
            if row["parent"]:
                self.event(row["parent"], "previous")
            self.db.execute("INSERT OR REPLACE INTO active VALUES(?,?)", (row["name"], row["id"]))
            self.event(row["id"], "active")

    def rollback(self, name, expected):
        with self.lock, self.db:
            if not expected or self.head(name) != expected:
                raise ValueError("Active capability changed.")
            parent = self.get(expected)["parent"]
            self.event(expected, "reverted")
            self.db.execute("DELETE FROM active WHERE name=?", (name,))
            if parent:
                self.db.execute("INSERT INTO active VALUES(?,?)", (name, parent))
                self.event(parent, "active")

    def cancel(self, key):
        with self.lock, self.db:
            if self.get(key)["stage"] not in ("review", "queued", "testing"):
                raise ValueError("Only pending jobs may be cancelled.")
            self.event(key, "cancelled")

    def execute(self, name, value):
        with self.lock:
            key = self.head(name)
            if not key:
                raise ValueError(
                    "Missing capability. Use build skill NAME | goal | example | expected."
                )
            row = self.get(key)
            steps = json.loads(row["steps"])
            if row["stage"] != "active" or review(steps, json.loads(row["tests"])) != row["digest"]:
                raise ValueError("Capability check failed.")
            return apply(steps, value)
