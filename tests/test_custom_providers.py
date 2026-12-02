import json

import pytest

from mia.gateway import factory
from mia.gateway.custom_providers import (
    CustomProviderConfig,
    CustomProviderError,
    CustomProviderStore,
    build_provider,
    normalize_provider_id,
    register_saved_providers,
    validate_config,
)
from mia.gateway.registry import ProviderRegistry


class FakeCreds:
    def __init__(self, keys=None):
        self.keys = keys or {}

    def get(self, provider_id):
        return self.keys.get(provider_id)


def cfg(**kw):
    base = dict(provider_id="groq", label="Groq", base_url="https://api.groq.com/openai/v1")
    base.update(kw)
    return CustomProviderConfig(**base)


@pytest.mark.parametrize("bad", ["", "1abc", "Has Space", "../x", "a" * 33, "ollama", "gemini"])
def test_rejects_bad_or_reserved_ids(bad):
    with pytest.raises(CustomProviderError):
        normalize_provider_id(bad)


def test_private_url_only_allowed_for_local_providers():
    with pytest.raises(CustomProviderError):
        validate_config(cfg(base_url="http://127.0.0.1:1234/v1", local=False))
    assert validate_config(cfg(base_url="http://127.0.0.1:1234/v1", local=True)).local is True
    with pytest.raises(CustomProviderError):
        validate_config(cfg(base_url="http://169.254.169.254/v1", local=True))


def test_cloud_provider_requires_key_but_local_does_not():
    with pytest.raises(CustomProviderError):
        build_provider(cfg(), None)
    assert build_provider(cfg(local=True, base_url="http://127.0.0.1:1234/v1"), None).data_local
    provider = build_provider(cfg(free_tier=True), "sk-x")
    assert provider.free_tier is True and provider.provider_id == "groq"


def test_store_round_trip_never_contains_keys(tmp_path):
    store = CustomProviderStore(tmp_path / "p.json")
    store.save(cfg(free_tier=True))
    text = (tmp_path / "p.json").read_text()
    assert "api_key" not in text and "sk-" not in text
    assert [c.provider_id for c in store.list()] == ["groq"]
    assert store.remove("groq") is True and store.remove("groq") is False
    assert store.list() == []


def test_corrupt_file_and_entries_are_ignored(tmp_path):
    path = tmp_path / "p.json"
    path.write_text("{not json")
    assert CustomProviderStore(path).list() == []
    path.write_text(json.dumps({"providers": [{"provider_id": "ollama", "base_url": "https://x.io"}, 5]}))
    assert CustomProviderStore(path).list() == []


def test_register_saved_skips_missing_keys(tmp_path):
    store = CustomProviderStore(tmp_path / "p.json")
    store.save(cfg())
    store.save(cfg(provider_id="openai", label="OpenAI", base_url="https://api.openai.com/v1"))
    registry = ProviderRegistry()
    registered = register_saved_providers(registry, FakeCreds({"groq": "k"}), store)
    assert registered == ["groq"] and registry.ids() == ("groq",)


def test_factory_loads_ui_added_providers(tmp_path, monkeypatch):
    for name in list(__import__("os").environ):
        if name.startswith("MIA_"):
            monkeypatch.delenv(name)
    monkeypatch.setenv("MIA_DATA_DIR", str(tmp_path))
    CustomProviderStore().save(cfg())
    monkeypatch.setattr(factory, "CredentialStore", lambda: FakeCreds({"groq": "k"}))
    assert factory.build_default_registry().ids() == ("groq", "ollama")


def _client(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    import mia.observatory.api as api
    from mia.gateway.service import ModelGateway
    from mia.observatory.api import create_app
    from mia.observatory.store import ObservatoryStore

    monkeypatch.setenv("MIA_DATA_DIR", str(tmp_path))
    saved = {}

    class MemStore:
        def set(self, pid, secret):
            saved[pid] = secret

        def get(self, pid):
            return saved.get(pid)

        def delete(self, pid):
            saved.pop(pid, None)

    monkeypatch.setattr(api, "CredentialStore", MemStore)
    gateway = ModelGateway(ProviderRegistry())
    client = TestClient(create_app(ObservatoryStore(tmp_path / "o.sqlite3"), gateway))
    return client, gateway, saved


def test_api_add_list_remove_provider(tmp_path, monkeypatch):
    client, gateway, saved = _client(tmp_path, monkeypatch)
    body = {"provider_id": "Groq", "label": "Groq", "base_url": "https://api.groq.com/openai/v1",
            "api_key": "sk-secret-1234567890", "free_tier": True}
    response = client.post("/api/gateway/custom-providers", json=body)
    assert response.status_code == 200, response.text
    assert "sk-secret" not in response.text
    assert saved["groq"] == "sk-secret-1234567890"
    assert "groq" in gateway.providers.ids()

    listing = client.get("/api/gateway/custom-providers").json()
    assert listing["items"][0]["provider_id"] == "groq" and listing["items"][0]["active"] is True
    assert "sk-secret" not in json.dumps(listing) and listing["presets"]
    assert "sk-secret" not in (tmp_path / "mia-providers.json").read_text()

    assert client.delete("/api/gateway/custom-providers/groq").json()["removed"] is True
    assert "groq" not in gateway.providers.ids() and "groq" not in saved


def test_api_rejects_reserved_private_and_keyless(tmp_path, monkeypatch):
    client, _, saved = _client(tmp_path, monkeypatch)
    url = "https://api.groq.com/openai/v1"
    for body in (
        {"provider_id": "gemini", "base_url": url, "api_key": "k" * 12},
        {"provider_id": "x1", "base_url": "http://127.0.0.1:9/v1", "api_key": "k" * 12},
        {"provider_id": "x2", "base_url": url, "api_key": ""},
    ):
        assert client.post("/api/gateway/custom-providers", json=body).status_code == 422
    assert saved == {}
