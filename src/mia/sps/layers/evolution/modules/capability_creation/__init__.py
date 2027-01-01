"""Prompt only for the owner's bounded task-priority contract."""

PRIORITY_PROMPT = """Write a single Python module containing exactly one function:
def priority(due, done, now):
    return <expression>
Inputs: due and now are comparable ISO local time strings YYYY-MM-DD HH:MM;
due may be empty. done is a boolean. Return 'completed' for completed tasks,
'undated' for unfinished tasks without a due date, 'due' for unfinished tasks
with due at or before now, and 'scheduled' for unfinished tasks with later due.
Only names due, done, now; string literals from these four outputs or empty,
booleans, comparisons, and/or/not, conditional expressions are allowed.
No imports, calls, attributes, decorators, annotations, comments, markdown,
tests, assignments, external side effects or other functions. Return source only.
"""


def generation_messages():
    return [{"role": "user", "content": PRIORITY_PROMPT}]

