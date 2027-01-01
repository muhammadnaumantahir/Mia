"""Explicit bounded local Ollama route for an interactive research trial."""

import json
import re
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from nina.sps.layers.evolution.modules.capability_creation import generation_messages
from nina.sps.layers.evolution.modules.capability_improvement import improvement_messages
from nina.sps.layers.verification.modules.validation.research_scenarios import BUDGET


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def local_ollama_generator(model):
    if not re.fullmatch(r"[A-Za-z0-9_.:/-]{1,128}", model):
        raise ValueError("Choose an installed local Ollama tag.")
    opener = build_opener(ProxyHandler({}), _NoRedirect())

    def generate(operation, context):
        messages = improvement_messages(**context) if context else generation_messages()
        payload = {"model": model, "messages": messages, "stream": False,
                   "options": {"num_predict": BUDGET["max_model_tokens"], "temperature": 0}}
        request = Request("http://127.0.0.1:11434/api/chat", data=json.dumps(payload).encode(),
                          headers={"Content-Type": "application/json"}, method="POST")
        with opener.open(request, timeout=BUDGET["model_timeout_seconds"]) as response:
            data = response.read(65537)
        if len(data) > 65536:
            raise ValueError("Model response above experiment budget.")
        try:
            source = json.loads(data)["message"]["content"]
            if not isinstance(source, str):
                raise ValueError("No model source.")
        except (KeyError, TypeError) as exc:
            raise ValueError("Invalid model response.") from exc
        return source.strip(), "ollama", model

    return generate
