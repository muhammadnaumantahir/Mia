"""Explainable growth decisions for the bounded research task domain."""


def decide_growth(*, permitted, fitness):
    alternatives = {
        "reuse": "Requires an active operation with witnessed success.",
        "adapt": "Configuration cannot supply an absent executable contract.",
        "improve": "Requires an existing revision and evidence of deficient behavior.",
        "compose": "No existing capability composition meets the priority contract.",
        "create": "A bounded candidate could supply an absent contract; approval and tests required.",
        "repair": "Requires witnessed failure of an existing revision.",
        "defer": "Preserve stable state without changing executable logic.",
    }
    if not permitted:
        operation, reason = "defer", "Request is outside the authorized research capability."
    elif fitness == "missing":
        operation, reason = "create", "An actual dispatch failed because the priority operation is absent."
    elif fitness == "executable":
        operation, reason = "reuse", "Existing active operation fulfilled the request."
    else:
        operation, reason = "defer", "Evidence is insufficient for a structural change."
    return {"operation": operation, "reason": reason, "alternatives": alternatives}
