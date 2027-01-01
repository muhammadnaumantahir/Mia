"""User-confirmed local memory. Relationships live with their source facts."""

import re
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

from .recall import terms

KINDS = {
    "working": "Working",
    "short": "Short-term",
    "long": "Long-term",
    "semantic": "Semantic",
    "episodic": "Episodic",
    "procedural": "Procedural",
    "personal": "Personal",
    "preferences": "Preferences",
    "project": "Project",
    "experience": "Experience",
    "prospective": "Prospective",
    "spatial": "Spatial",
    "social": "Social",
}


_RELATION = re.compile(
    r"(?P<subject>.+?)\s+(?P<relation>works on|works at|is based in|is located in|"
    r"depends on|is part of|belongs to|is built with|was created by|"
    r"uses|owns|prefers|created|needs|is|use karta hai|use karti hai)\s+(?P<value>.+)",
    re.IGNORECASE,
)


def draft_fact(text):
    """Extract a proposed relationship locally. Only an explicit save persists it."""
    line = " ".join(text.split()).rstrip(".")
    if not line or len(line) > 1200 or "?" in line or "؟" in line:
        return {}
    match = _RELATION.fullmatch(line)
    if match:
        return match.groupdict()
    roman = re.fullmatch(r"(.+?) (.+?) use (?:karta|karti) hai", line, re.IGNORECASE)
    if roman:
        return dict(subject=roman[1], relation="uses", value=roman[2])
    return {}


def utc_now():
    return int(datetime.now(UTC).timestamp())


class MemoryStore:
    def __init__(self, folder):
        path = ":memory:"
        if folder:
            Path(folder).mkdir(parents=True, exist_ok=True)
            path = Path(folder) / "nina-core.sqlite3"
        self.db = sqlite3.connect(path, timeout=2)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA secure_delete=ON")
        schema = """
            (id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT, subject TEXT, relation TEXT,
            value TEXT, source TEXT, importance INTEGER, confidence INTEGER,
            created INTEGER, updated INTEGER, last_used INTEGER, expires INTEGER,
            UNIQUE(kind,subject,relation,value))
        """
        self.db.execute("CREATE TABLE IF NOT EXISTS facts " + schema)
        self.db.execute("CREATE TEMP TABLE session " + schema)

    def save(self, item):
        kind = item["kind"]
        if kind not in KINDS:
            raise ValueError("Choose a memory type.")
        table = "session" if kind == "working" else "facts"
        subject, relation, value = (item[k].strip() for k in ("subject", "relation", "value"))
        if (
            not subject
            or not relation
            or not value
            or max(len(subject), len(relation)) > 100
            or len(value) > 1000
        ):
            raise ValueError("Enter a subject, relationship and value within their limits.")
        confidence, importance = int(item["confidence"]), int(item["importance"])
        if not 0 <= confidence <= 100 or not 1 <= importance <= 5:
            raise ValueError("Choose confidence from 0–100 and importance from 1–5.")
        now = utc_now()
        days = int(item.get("days", 0))
        if not 0 <= days <= 3650:
            raise ValueError("Choose an expiry within ten years.")
        expires = now + days * 86400 if days else 0
        if kind == "short" and not days:
            expires = now + 86400
        if item.get("id") and "previousDays" in item and int(item["previousDays"]) == days:
            stored = self.db.execute(
                f"SELECT expires FROM {table} WHERE id=? AND kind=?", (item["id"], kind)
            ).fetchone()
            if stored:
                expires = stored["expires"]
        fields = (subject, relation, value, importance, confidence, now, expires)
        with self.db:
            if item.get("id"):
                cursor = self.db.execute(
                    f"""UPDATE {table} SET subject=?,relation=?,value=?,importance=?,confidence=?,
                    updated=?,expires=? WHERE id=? AND kind=?""",
                    (*fields, item["id"], kind),
                )
                if not cursor.rowcount:
                    raise ValueError("The memory no longer exists.")
            else:
                self.db.execute(
                    f"""INSERT INTO {table} (subject,relation,value,importance,confidence,
                    updated,expires,kind,created,source,last_used)
                    VALUES (?,?,?,?,?,?,?,?,?,'User',0)""",
                    (*fields, kind, now),
                )

    def forget(self, kind, key):
        table = "session" if kind == "working" else "facts"
        with self.db:
            self.db.execute(f"DELETE FROM {table} WHERE kind=? AND id=?", (kind, key))

    def records(self):
        now = utc_now()
        with self.db:
            for table in ("facts", "session"):
                self.db.execute(f"DELETE FROM {table} WHERE expires>0 AND expires<=?", (now,))
        rows = [
            dict(row)
            for row in self.db.execute(
                "SELECT * FROM facts UNION ALL SELECT * FROM session ORDER BY updated DESC,id DESC"
            )
        ]

        seen = set()
        for row in rows:
            identity = tuple(
                " ".join(row[k].casefold().split()) for k in ("subject", "relation", "value")
            )
            if identity in seen:
                row["review"] = "Possible duplicate"
            elif now - row["updated"] >= 90 * 86400:
                row["review"] = "Review after 90 days"
            else:
                row["review"] = ""
            seen.add(identity)
        return rows

    def recall(self, question):
        wanted = terms(question)
        ranked = []
        for row in self.records():
            line = " ".join(row[k] for k in ("subject", "relation", "value"))
            score = len(wanted & terms(line))
            if score and row["confidence"] > 0:
                ranked.append(
                    ((score, row["importance"], row["confidence"], row["updated"]), line, row)
                )
        top = []
        seen = set()
        for entry in sorted(ranked, key=lambda entry: entry[0], reverse=True):
            key = " ".join(entry[1].casefold().split())
            if key not in seen:
                seen.add(key)
                top.append(entry)
            if len(top) == 3:
                break
        with self.db:
            for _, _, row in top:
                table = "session" if row["kind"] == "working" else "facts"
                self.db.execute(
                    f"UPDATE {table} SET last_used=? WHERE id=?", (utc_now(), row["id"])
                )
        return [line for _, line, _ in top]
