"""Append-only local research ledger; event hashes bind ordered evidence."""

import hashlib
import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


def _hash(value):
    return hashlib.sha256(_canonical(value).encode("utf-8")).hexdigest()


class ResearchLedger:
    """Atomic append and ordered, integrity-checked reads.

    No mutation API; SQLite triggers reject ordinary changes. A local owner with
    arbitrary database access is outside the hash chain's trust boundary.
    """

    def __init__(self, folder):
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        self.path = folder / "research-events.sqlite3"
        with closing(sqlite3.connect(self.path)) as db, db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS events(
                    sequence INTEGER PRIMARY KEY,
                    event_id TEXT UNIQUE NOT NULL,
                    run_id TEXT NOT NULL,
                    previous_hash TEXT NOT NULL,
                    event_hash TEXT NOT NULL,
                    body TEXT NOT NULL
                );
                CREATE TRIGGER IF NOT EXISTS event_no_update BEFORE UPDATE ON events
                    BEGIN SELECT RAISE(ABORT, 'Research events are immutable'); END;
                CREATE TRIGGER IF NOT EXISTS event_no_delete BEFORE DELETE ON events
                    BEGIN SELECT RAISE(ABORT, 'Research events are immutable'); END;
            """)

    @staticmethod
    def _read(db):
        previous = ""
        records = []
        for sequence, event_id, run_id, prior, event_hash, body in db.execute(
            "SELECT sequence,event_id,run_id,previous_hash,event_hash,body FROM events "
            "ORDER BY sequence"
        ):
            event = json.loads(body)
            envelope = {
                "sequence": sequence, "event_id": event_id, "run_id": run_id,
                "previous_hash": prior, "event": event,
            }
            if sequence != len(records) + 1 or prior != previous or _hash(envelope) != event_hash:
                raise ValueError("Research ledger integrity check failed.")
            records.append({**envelope, "event_hash": event_hash})
            previous = event_hash
        return records

    def records(self):
        with closing(sqlite3.connect(self.path)) as db:
            return self._read(db)

    def append(self, kind, details, *, run_id=None, expected_head=None):
        if not isinstance(kind, str) or not kind or not isinstance(details, dict):
            raise ValueError("Invalid research event.")
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            records = self._read(db)
            head = records[-1]["event_hash"] if records else ""
            if expected_head is not None and expected_head != head:
                raise ValueError("Research ledger changed; review again.")
            if run_id is not None and not any(row["run_id"] == run_id for row in records):
                raise ValueError("Cannot link to an unknown research run.")
            envelope = {
                "sequence": len(records) + 1,
                "event_id": uuid4().hex,
                "run_id": run_id or uuid4().hex,
                "previous_hash": records[-1]["event_hash"] if records else "",
                "event": {
                    "kind": kind,
                    "utc": datetime.now(timezone.utc).isoformat(),
                    "details": json.loads(_canonical(details)),
                },
            }
            event_hash = _hash(envelope)
            db.execute(
                "INSERT INTO events VALUES (?,?,?,?,?,?)",
                (envelope["sequence"], envelope["event_id"], envelope["run_id"],
                 envelope["previous_hash"], event_hash, _canonical(envelope["event"])),
            )
            return {**envelope, "event_hash": event_hash}
