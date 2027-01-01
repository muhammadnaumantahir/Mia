"""Trusted gates for approval of the exact independently verified candidate."""


def require_tested_review(record, event_hash):
    if record["event_hash"] != event_hash or record["event"]["kind"] != "candidate_tested":
        raise ValueError("Review the exact tested candidate before approving.")
    details = record["event"]["details"]
    if not details["verification"]["passed"]:
        raise ValueError("Failed candidates cannot be approved.")
    return details
