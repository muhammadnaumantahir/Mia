"""Select improvement from observed feedback rather than candidate retries."""


def feedback_strategy(*, unserved, supports_importance):
    alternatives = [
        {"operation": "reuse", "evaluation": "Current revision already expresses importance."
         if supports_importance else "Current revision has no importance output."},
        {"operation": "adapt", "evaluation": "Changing dates would alter the existing deadline contract."},
        {"operation": "improve", "evaluation": f"{unserved} distinct marked tasks have unserved feedback."},
        {"operation": "defer", "evaluation": "Preserves current revision when evidence is insufficient."},
    ]
    if supports_importance:
        operation, reason = "reuse", "The current revision already supports importance feedback."
    elif unserved >= 2:
        operation, reason = "improve", "Repeated distinct importance feedback is not served by the active revision."
    else:
        operation, reason = "defer", "At least two distinct unserved importance signals are required."
    return {"operation": operation, "reason": reason, "alternatives": alternatives}
