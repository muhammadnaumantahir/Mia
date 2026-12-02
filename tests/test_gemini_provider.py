import json

import httpx
import pytest
import respx

from mia.gateway.contracts import ModelRequest
from mia.gateway.gemini import FREE_TIER_MODELS, GEMINI_BASE_URL, GeminiProvider


@pytest.mark.asyncio
@respx.mock
async def test_gemini_discovers_only_published_free_tier_models_as_free():
    route = respx.get(GEMINI_BASE_URL.rstrip("/") + "/models").mock(
        return_value=httpx.Response(
            200,
            json={"data": [
                {"id": "models/gemini-3.8-flash"},
                {"id": "models/gemini-3.1-flash-lite"},
                {"id": "gemini-4-argon"},
                {"id": "models/gemini-3.6-flash"},
            ]},
        )
    )
    provider = GeminiProvider("test-gemini-api-key")
    models = await provider.list_models()

    assert {model.model_id for model in models} == {
        "gemini-3.8-flash",
        "gemini-3.6-flash",
        "gemini-3.1-flash-lite",
    }
    assert {model.model_id for model in models if model.free_tier} == {
        "gemini-3.8-flash",
        "gemini-3.1-flash-lite",
        "gemini-3.6-flash",
    }
    assert "gemini-4-argon" not in FREE_TIER_MODELS
    assert "gemini-3.1-flash-lite" in FREE_TIER_MODELS
    assert route.calls[0].request.headers["Authorization"] == "Bearer test-gemini-api-key"
    assert all("tools" not in model.capabilities for model in models)


@pytest.mark.asyncio
@respx.mock
async def test_gemini_completion_uses_google_openai_compatible_endpoint():
    route = respx.post(GEMINI_BASE_URL.rstrip("/") + "/chat/completions").mock(
        return_value=httpx.Response(
            200,
            json={"choices": [{"message": {"content": "Hello from Gemini"}}]},
        )
    )
    provider = GeminiProvider("test-gemini-api-key")
    from mia.gateway.contracts import ModelCandidate

    candidate = ModelCandidate(
        provider_id="gemini",
        model_id="gemini-3.8-flash",
        capabilities=frozenset({"chat"}),
        context_window=1_000_000,
        free_tier=True,
        healthy=True,
        enabled=True,
    )
    response = await provider.complete(
        candidate,
        ModelRequest(task_type="chat", prompt="Say hello"),
    )
    assert response.content == "Hello from Gemini"
    assert route.calls[0].request.headers["Authorization"] == "Bearer test-gemini-api-key"
    assert route.calls[0].request.url.path.endswith("/chat/completions")
    assert route.calls[0].request.content is not None
    assert json.loads(route.calls[0].request.content)["model"] == "gemini-3.8-flash"
