"""Generate a bounded improvement or repair prompt from reviewed capability source."""

from nina.sps.layers.evolution.modules.capability_creation import PRIORITY_PROMPT


def improvement_messages(source, *, importance):
    contract = PRIORITY_PROMPT
    if importance:
        contract = contract.replace("exactly one function", "exactly two functions").replace(
            "or other functions", "or any other functions"
        )
        contract += (
            "\nAfter priority, define exactly def importance(important): with one return expression. "
            "important is a boolean; return 'high' when true and 'normal' when false. "
            "Allowed second-function syntax: important, boolean constants, 'high', 'normal', "
            "not and conditional expressions. Preserve deadline classification.\n"
        )
    return [{"role": "user", "content": contract + "\nCurrent reviewed or faulty module:\n" + source}]
