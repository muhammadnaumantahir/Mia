"""Independent trusted acceptance oracle for the generated priority capability."""

import hashlib
from pathlib import Path
from time import perf_counter_ns

from nina.sps.layers.verification.modules.sandbox_validation import priority_module
from nina.sps.layers.verification.modules.sandbox_validation.priority_module import PriorityModule

SUITE = "nina.task.priority.v1"
# Fixed inputs; expected results are not supplied or modified by the candidate.
CASES = (
    ("overdue", "2030-04-04 09:00", False, "2030-04-05 12:00", "due"),
    ("boundary", "2030-04-05 12:00", False, "2030-04-05 12:00", "due"),
    ("future", "2030-04-05 12:01", False, "2030-04-05 12:00", "scheduled"),
    ("undated", "", False, "2030-04-05 12:00", "undated"),
    ("completed-dated", "2030-04-04 09:00", True, "2030-04-05 12:00", "completed"),
    ("completed-undated", "", True, "2030-04-05 12:00", "completed"),
    ("other-year", "2029-12-31 23:59", False, "2030-01-01 00:00", "due"),
    ("other-future-year", "2031-01-01 00:00", False, "2030-12-31 23:59", "scheduled"),
)


def verify_priority(source):
    started = perf_counter_ns()
    suite_hash = hashlib.sha256(
        Path(__file__).read_bytes() + b"\0" + Path(priority_module.__file__).read_bytes()
    ).hexdigest()
    checks = {}
    try:
        module = PriorityModule(source)
    except ValueError:
        checks["restricted source"] = False
    else:
        checks["restricted source"] = True
        for name, due, done, now, expected in CASES:
            try:
                checks[name] = module.classify(due, done, now) == expected
            except ValueError:
                checks[name] = False
    return {
        "suite": SUITE, "suite_sha256": suite_hash,
        "checks": checks, "passed": all(checks.values()),
        "elapsed_ms": (perf_counter_ns() - started) / 1_000_000,
        "isolation": "bounded AST interpreter (no candidate Python execution)",
    }
