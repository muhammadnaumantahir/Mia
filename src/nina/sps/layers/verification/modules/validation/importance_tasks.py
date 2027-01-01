"""Independent regression and importance oracle for the second priority contract."""

import hashlib
from pathlib import Path
from time import perf_counter_ns

from nina.sps.layers.verification.modules.sandbox_validation import importance_module
from nina.sps.layers.verification.modules.sandbox_validation.importance_module import ImportanceModule
from nina.sps.layers.verification.modules.validation.priority_tasks import verify_priority

SUITE = "nina.task.priority.v2"


def verify_importance(source):
    started = perf_counter_ns()
    regression = verify_priority("")
    suite_hash = hashlib.sha256(
        Path(__file__).read_bytes() + b"\0" + Path(importance_module.__file__).read_bytes()
        + b"\0" + regression["suite_sha256"].encode()
    ).hexdigest()
    checks = {}
    try:
        module = ImportanceModule(source)
    except ValueError:
        checks["restricted source"] = False
    else:
        checks["restricted source"] = True
        regression = verify_priority(module.priority_source)
        checks.update({"v1 " + name: result for name, result in regression["checks"].items()})
        checks["important"] = module.importance(True) == "high"
        checks["normal"] = module.importance(False) == "normal"
    return {
        "suite": SUITE, "suite_sha256": suite_hash, "checks": checks,
        "passed": all(checks.values()), "elapsed_ms": (perf_counter_ns() - started) / 1_000_000,
        "isolation": "bounded AST interpreter (no candidate Python execution)",
    }
