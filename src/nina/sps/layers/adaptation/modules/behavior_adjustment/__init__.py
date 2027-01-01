"""Task read policy adapts bounded SQLite fetches to the chosen resource context."""


def task_batch_size(constrained: bool) -> int:
    return 2 if constrained else 64
