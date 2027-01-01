"""Single-use, short-lived desktop action reviews."""
import secrets
from threading import Lock
from time import monotonic
from fastapi import HTTPException

_lock = Lock()
_pending = {}

def issue(plan):
    with _lock:
        now = monotonic()
        for key in list(_pending):
            if _pending[key][0] <= now:
                del _pending[key]
        if len(_pending) >= 32:
            raise HTTPException(429, "Too many pending reviews.")
        key = secrets.token_urlsafe(24)
        _pending[key] = (now+60, plan)
        return key

def consume(key):
    with _lock:
        entry = _pending.pop(key, None)
    if not entry or entry[0] <= monotonic():
        raise HTTPException(409, "Review expired or already used.")
    return entry[1]
