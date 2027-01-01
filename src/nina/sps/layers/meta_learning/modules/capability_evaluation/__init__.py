"""Fitness evaluation from observed task dispatch, not model interpretation."""


def evaluate_dispatch(*, active, outcome):
    if outcome == "unavailable" and not active:
        return {"fitness": "missing", "reason": "Requested operation is absent from active registry."}
    if outcome == "completed" and active:
        return {"fitness": "executable", "reason": "Active operation returned a real workflow result."}
    return {"fitness": "unverified", "reason": "No successful, registered execution was witnessed."}
