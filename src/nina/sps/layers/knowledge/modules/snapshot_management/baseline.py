"""Freeze the real baseline source, manifest, static graph and acceptance evidence."""

import hashlib
import json
import sqlite3
from contextlib import closing
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

from nina.sps.architecture import SPS_ARCHITECTURE_VERSION, SPS_LAYERS
from nina.sps.layers.knowledge.modules.code_knowledge_graph.indexing import index_python_package
from nina.sps.layers.verification.modules.validation.baseline_tasks import verify_baseline
from nina.sps.layers.software_dna.modules.capability_registry import TaskCapabilityRegistry


def canonical_json(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def capture_sources(root):
    """Capture Python and QML source only; never settings, data, secrets or symlinks."""
    sources = {}
    for path in sorted(root.rglob("*")):
        if path.suffix not in {".py", ".qml"} or not path.is_file():
            continue
        relative = path.relative_to(root)
        if path.is_symlink() or any(parent.is_symlink() for parent in path.parents):
            continue
        if any(part.startswith(".") or part == "__pycache__" for part in relative.parts):
            continue
        raw = path.read_bytes()
        sources[relative.as_posix()] = {
            "sha256": hashlib.sha256(raw).hexdigest(),
            # Decode without universal newline conversion so bytes are reproducible.
            "text": raw.decode("utf-8"),
        }
    return sources


def capture_baseline():
    root = Path(__file__).resolve().parents[5]
    sources = capture_sources(root)
    registry = TaskCapabilityRegistry().export()
    for capability in registry:
        if sources[capability["source_path"]]["sha256"] != capability["source_sha256"]:
            raise ValueError("Source changed while capturing baseline.")
    with TemporaryDirectory() as temp:
        package = Path(temp) / "nina"
        for source_path, evidence in sources.items():
            path = package / source_path
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(evidence["text"].encode("utf-8"))
        graph = index_python_package(package).to_dict()
    if graph["issues"]:
        raise ValueError("Baseline contains unindexed Python modules.")
    evidence = verify_baseline()
    if capture_sources(root) != sources:
        raise ValueError("Source changed during baseline verification.")
    return {
        "schema_version": 1,
        "architecture_version": SPS_ARCHITECTURE_VERSION,
        "manifest": [asdict(layer) for layer in SPS_LAYERS],
        "source": sources,
        "graph": graph,
        "registry": registry,
        "verification": evidence,
        "model_configuration": {"provider": None, "model": None, "reason": "No model invoked"},
    }


class BaselineStore:
    """Single immutable Day 0 record; hash checked on every read.

    SQLite atomic insertion prevents partial snapshots and competing overwrites.
    This detects corruption, not a malicious owner with arbitrary database access.
    """

    def __init__(self, folder):
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        self.path = folder / "research-baseline.sqlite3"
        with closing(sqlite3.connect(self.path)) as db, db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS baseline (
                    singleton INTEGER PRIMARY KEY CHECK(singleton=1),
                    captured_at TEXT NOT NULL,
                    snapshot_id TEXT NOT NULL,
                    payload TEXT NOT NULL
                );
                CREATE TRIGGER IF NOT EXISTS baseline_no_update BEFORE UPDATE ON baseline
                    BEGIN SELECT RAISE(ABORT, 'Baseline is immutable'); END;
                CREATE TRIGGER IF NOT EXISTS baseline_no_delete BEFORE DELETE ON baseline
                    BEGIN SELECT RAISE(ABORT, 'Baseline is immutable'); END;
            """)

    @staticmethod
    def _read(db):
        row = db.execute(
            "SELECT captured_at,snapshot_id,payload FROM baseline WHERE singleton=1"
        ).fetchone()
        if row is None:
            return None
        captured_at, snapshot_id, payload = row
        if digest(canonical_json([captured_at, payload])) != snapshot_id:
            raise ValueError("Baseline integrity check failed.")
        return {"captured_at": captured_at, "snapshot_id": snapshot_id, **json.loads(payload)}

    def read(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            return self._read(db)

    def freeze(self):
        existing = self.read()
        if existing is not None:
            return existing
        payload = canonical_json(capture_baseline())
        captured_at = datetime.now(timezone.utc).isoformat()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute(
                "INSERT OR IGNORE INTO baseline VALUES (1,?,?,?)",
                (captured_at, digest(canonical_json([captured_at, payload])), payload),
            )
            return self._read(db)
