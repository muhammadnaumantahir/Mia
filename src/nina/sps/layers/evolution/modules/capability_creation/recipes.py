"""A finite, text-only instruction language. Candidates are data, never Python."""

import json
import re

OPS = {
    "trim": str.strip,
    "upper": str.upper,
    "lower": str.lower,
    "normalize": lambda s: " ".join(s.split()),
    "slug": lambda s: re.sub(r"[^\w]+", "-", s.lower()).strip("-"),
    "sort": lambda s: "\n".join(sorted(s.splitlines())),
    "unique": lambda s: "\n".join(dict.fromkeys(s.splitlines())),
    "words": lambda s: str(len(s.split())),
    "characters": lambda s: str(len(s)),
    "reverse": lambda s: s[::-1],
    "lines": lambda s: "\n".join(s.split()),
    "title": str.title,
    "csv": lambda s: ", ".join(s.splitlines()),
    "digits": lambda s: "".join(c for c in s if c.isdigit()),
}


def specification(arg):
    fields = [v.strip() for v in arg.split("|")]
    if len(fields) != 4 or not all(fields) or not re.fullmatch("[a-z][a-z0-9-]{1,31}", fields[0]):
        raise ValueError("Use build skill short-name | goal | example input | expected output")
    return fields


def prompt(goal):
    return (
        "Plan a reusable text capability. Return only a JSON list of 1-6 operation names "
        "from " + json.dumps(list(OPS)) + ". sort and unique operate on lines. lines splits words "
        "to separate lines. csv joins lines. Return [] if unsupported. Goal: " + goal
    )


def apply(steps, value):
    if len(value) > 12000:
        raise ValueError("Input too long.")
    for operation in steps:
        value = OPS[operation](value)
        if len(value) > 24000:
            raise ValueError("Result too large.")
    return value


def direct(goal):
    ops = [v.strip().lower() for v in goal.split(" then ")]
    return ops if all(v in OPS for v in ops) else None
