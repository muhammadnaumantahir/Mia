"""Bounded user-directed tool proposals. No model-supplied scripts."""

import json
import re

from .everyday import ALIASES, PREFIX, parse
from .expanded import ARGUMENTS,FIXED,MANUAL,live_intent

COMMANDS = {
    **FIXED,
    "performance": "analyze performance",
    "disk": "disk analysis",
    "developer": "developer status",
    "startup": "startup apps",
    "usage": "app usage",
    "cleanup": "review cleanup",
    "startup_settings": "manage startup apps",
    "monitors": "list monitors",
    "profile": "voice status",
    "summary": "summarize results",
}
ARGS = {
    **ARGUMENTS,
    "active": "active window",
    "monitor": "monitor",
    "discover": "pilot discover",
    "scroll": "pilot scroll",
    "daily": "daily brief",
    "plan": "plan",
}
EXCLUDED = {
    *MANUAL,
    "plan",
    "cleanup",
    "disconnect",
    "forget",
    "enroll",
    "startup_settings",
    "summary",
    "draft",
    "event",
    "float",
    "help",
}
NAMES = set(COMMANDS) | set(ARGS) | set(ALIASES) | set(PREFIX) | {"brightness", "volume"}


def interpret(text, previous=""):
    if not text.isprintable() or len(text) > 500:
        return None
    clean = re.sub(
        r"^(?:hey )?nina[, ]+|^(?:please|can you|could you|zara) +", "", text.strip(), flags=re.I
    )
    clean = re.sub(r"^(?:please|can you|could you|zara) +", "", clean, flags=re.I)
    key = clean.lower().strip(" ?.!")
    if key in {"again", "dobara", "repeat that"} and previous:
        return previous
    for kind, phrase in COMMANDS.items():
        if key == phrase:
            return kind, ""
    for kind, phrase in ARGS.items():
        if clean.lower().startswith(phrase + " ") and clean[len(phrase) :].strip():
            return kind, clean[len(phrase) :].strip()
    if re.search(r"\b(laptop|pc|computer|system)\b.*\b(slow|sust|lagging|hang)\b", key):
        return "performance", ""
    if re.fullmatch(
        r"(?:show|check|batao) (?:my )?(?:pc |system )?(?:performance|ram usage|cpu usage)", key
    ):
        return "performance", ""
    if match := re.fullmatch(
        r"(.{1,60}) (?:ka|mein) (?:mausam|weather)(?: kaisa hai| batao)?", key
    ):
        return "weather", match[1]
    if match := re.fullmatch(
        r"(?:set )?(volume|brightness|awaaz) (?:to )?(\d{1,3})(?: percent|%)?(?: kar do)?", key
    ):
        return parse(match[1] + " " + match[2])
    return parse(clean) or live_intent(clean)


def sequence(text, previous=None):
    if len(text) > 500 or not text.isprintable():
        return []
    if any(text.lower().startswith(arg+" ") for arg in ARGUMENTS.values()):
        direct=interpret(text,previous)
        if direct and direct[0] in MANUAL:
            return [direct]
    pieces = re.split(r"\s+(?:and then|then|us ke baad|phir|aur phir)\s+", text, flags=re.I)
    if len(pieces) > 5:
        return []
    steps = [interpret(p, previous) for p in pieces]
    if len(steps) > 1 and any(not s or s[0] in EXCLUDED for s in steps):
        return []
    return steps if all(steps) else []


def proposal(raw, blocked):
    rows = json.loads(raw)
    if not isinstance(rows, list) or not 1 <= len(rows) <= 5:
        raise ValueError("Choose one to five supported steps.")
    plan = []
    for row in rows:
        action = interpret(row) if isinstance(row, str) else None
        if not action or action[0] in EXCLUDED or action[0] in blocked:
            raise ValueError("Unsupported or disabled action.")
        plan.append(action)
    return plan


def instructions(blocked):
    catalog = {
        **{k: v.split("|")[0] for k, v in ALIASES.items()},
        **COMMANDS,
        **{k: v.split("|")[0] + " ARG" for k, v in {**PREFIX, **ARGS}.items()},
        "volume": "volume 50",
        "brightness": "brightness 50",
    }
    return (
        "Translate English or Roman Urdu requests into a JSON array of 1-5 command strings. "
        "Use only this list. Replace ARG with user-specified values. Pilot uses exact "
        "TITLE | CONTROL. Use pilot windows for unknown titles. Do not invent targets. "
        "If impossible return []. No prose. "
        + json.dumps([v for k, v in catalog.items() if k not in EXCLUDED | blocked])
    )
