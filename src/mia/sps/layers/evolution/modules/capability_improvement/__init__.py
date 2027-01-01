"""Adapted from Nina's capability_improvement prompt for a single contract."""
import ast
from ..capability_creation import PRIORITY_PROMPT
from mia.sps.layers.verification.modules.sandbox_validation.priority_module import PriorityModule


def size(source):
    return sum(1 for _ in ast.walk(PriorityModule(source).expression))


def improvement_messages(source, failures=()):
    instruction = "Simplify the expression using fewer AST nodes. Preserve every result."
    if failures:
        instruction = "Correct these failed checks: " + ", ".join(failures)
    return [{"role": "user", "content": PRIORITY_PROMPT + "\n" + instruction +
             "\nCurrent reviewed or faulty module:\n" + source}]
