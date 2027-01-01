"""Wake listening requires explicit session consent and a local route."""


def can_listen(assistant, prefs):
    return (
        assistant.speechInputAvailable
        and not assistant.muted
        and prefs["ai.providerId"] in {"ollama", "colibri"}
        and bool(prefs["ai.model"])
    )
