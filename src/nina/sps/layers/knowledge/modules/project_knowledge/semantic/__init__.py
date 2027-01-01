"""Bounded semantic ranking and session cache for local document retrieval."""

import math
from array import array
from hashlib import sha256

MAX_CHUNKS = 256
BATCH_SIZE = 8
MAX_DIMENSIONS = 4096


def vectors(body, expected, dimensions=None):
    """Validate a complete batch before updating any cache entry."""
    raw = body.get("embeddings") if isinstance(body, dict) else None
    if not isinstance(raw, list) or len(raw) != expected:
        raise ValueError("Invalid embedding count.")
    result = []
    for row in raw:
        if not isinstance(row, list) or not 1 <= len(row) <= MAX_DIMENSIONS:
            raise ValueError("Invalid embedding dimensions.")
        if dimensions is None:
            dimensions = len(row)
        if len(row) != dimensions:
            raise ValueError("Embedding dimensions changed.")
        try:
            if any(type(v) not in (float, int) or not math.isfinite(v) for v in row):
                raise ValueError
            norm = math.hypot(*row)
            if not norm or not math.isfinite(norm):
                raise ValueError
            result.append(array("f", (v / norm for v in row)))
        except (ValueError, OverflowError):
            raise ValueError("Invalid embedding values.") from None
    return result


def chunk_key(row):
    path, line, body = row
    return path, line, sha256(body.encode("utf-8")).hexdigest()


def rank(query, rows, cache):
    """Return at most four positive matches, preserving original source locations."""
    scored = []
    for i, row in enumerate(rows):
        vector = cache[chunk_key(row)]
        score = math.fsum(a * b for a, b in zip(query, vector, strict=True))
        if score > 0:
            scored.append((score, i, row))
    scored.sort(key=lambda item: (-item[0], item[1]))
    return [
        f"{path} · {'page' if path.lower().endswith('.pdf') else 'line'} {line}\n{body.strip()}"
        for _, _, (path, line, body) in scored[:4]
    ]
