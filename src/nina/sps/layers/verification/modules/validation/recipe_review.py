"""Independent schema, dependencies, trusted examples and regression checks."""

import hashlib
import json

from nina.sps.layers.evolution.modules.capability_creation.recipes import OPS, apply


def review(steps, examples):
    if (
        not isinstance(steps, list)
        or not 1 <= len(steps) <= 6
        or any(type(s) is not str or s not in OPS for s in steps)
    ):
        raise ValueError("Rejected operation or unsupported dependency.")
    if not examples:
        raise ValueError("Missing independently supplied example.")
    for before, expected in examples:
        if apply(steps, before) != expected:
            raise ValueError("Rejected: candidate failed a user example or regression.")
    for value in ("", " alpha  beta ", "ABC\nABC\n123", "اردو 123", "x" * 1200):
        result = apply(steps, value)
        if not isinstance(result, str) or result != apply(steps, value):
            raise ValueError("Non-deterministic result.")
    raw = json.dumps([steps, examples], ensure_ascii=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode()).hexdigest()
