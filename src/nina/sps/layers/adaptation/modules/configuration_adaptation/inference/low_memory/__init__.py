"""Bound prior local context while preserving complete turns."""


def compact_history(messages):
    """Keep the current request intact and include only recent complete exchanges."""
    if not messages:
        return []
    prefix = messages[:1] if messages[0]["role"] == "system" else []
    remaining = 3000 - len(messages[-1]["content"])
    start = len(messages) - 1
    while start >= len(prefix) + 2:
        pair = messages[start - 2 : start]
        remaining -= sum(len(row["content"]) for row in pair)
        if remaining < 0 or [row["role"] for row in pair] != ["user", "assistant"]:
            break
        start -= 2
    return prefix + messages[start:]
