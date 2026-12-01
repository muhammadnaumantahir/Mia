"""Google Gemini API adapter using its OpenAI-compatible endpoint.

Only models listed as Free Tier on Google's published pricing page are eligible
for Mia's free route. Account/project eligibility is still enforced by Google;
403/429 responses are surfaced and never trigger paid fallback.
"""
from __future__ import annotations

from dataclasses import replace

from .providers import OpenAICompatibleProvider

GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
FREE_TIER_MODELS = frozenset({
    "gemini-3.8-flash",
    "gemini-3.6-flash",
    "gemini-3.1-flash-lite",
})


class GeminiProvider(OpenAICompatibleProvider):
    """Gemini chat provider with a strict, versioned free-model allowlist."""

    def __init__(self, api_key: str, *, timeout: float = 90.0) -> None:
        if not api_key or not api_key.strip():
            raise ValueError("A Gemini API key is required")
        super().__init__(
            "gemini",
            GEMINI_BASE_URL,
            api_key=api_key.strip(),
            timeout=timeout,
            free_tier=True,
            model_context_window=1_000_000,
            supports_tools=False,
            supports_json_schema=False,
            data_local=False,
            allow_private_url=False,
        )

    async def list_models(self):
        candidates = await super().list_models()
        eligible = []
        for candidate in candidates:
            # Google's model-list response may prefix IDs with "models/".
            # The OpenAI-compatible completion endpoint expects the bare model ID.
            model_id = candidate.model_id.rsplit("/", 1)[-1]
            if model_id in FREE_TIER_MODELS:
                eligible.append(replace(candidate, model_id=model_id, free_tier=True))
        return eligible
