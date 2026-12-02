"""Owner-added AI providers that are managed from the UI instead of environment files.

Only non-secret settings (id, label, base URL, flags) are saved to a JSON file in
the data directory. API keys go to the OS credential store, never to this file.
Every provider is an ordinary OpenAI-compatible endpoint behind Mia's own
gateway, so routing, budgets, fallback and health apply to it unchanged.
"""

from __future__ import annotations

import json
import os
import re
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .providers import OpenAICompatibleProvider
from .registry import ProviderRegistry
from .urlpolicy import UnsafeProviderURL, validate_provider_url

RESERVED_IDS = frozenset({"ollama", "gemini", "freellmapi", "omniroute"})
_ID_RE = re.compile(r"[a-z][a-z0-9_-]{0,31}")
MAX_PROVIDERS = 24

# Well-known OpenAI-compatible endpoints offered as one-click presets.
# ``local`` presets run on the owner's machine and may not need a key.
PRESETS: tuple[dict[str, Any], ...] = (
    {"preset": "openrouter", "label": "OpenRouter", "base_url": "https://openrouter.ai/api/v1", "local": False},
    {"preset": "groq", "label": "Groq", "base_url": "https://api.groq.com/openai/v1", "local": False},
    {"preset": "openai", "label": "OpenAI", "base_url": "https://api.openai.com/v1", "local": False},
    {"preset": "mistral", "label": "Mistral", "base_url": "https://api.mistral.ai/v1", "local": False},
    {"preset": "together", "label": "Together AI", "base_url": "https://api.together.xyz/v1", "local": False},
    {"preset": "deepseek", "label": "DeepSeek", "base_url": "https://api.deepseek.com/v1", "local": False},
    {"preset": "lmstudio", "label": "LM Studio (this PC)", "base_url": "http://127.0.0.1:1234/v1", "local": True},
    {"preset": "custom", "label": "Other (any OpenAI-compatible URL)", "base_url": "", "local": False},
)


class CustomProviderError(ValueError):
    """The requested provider configuration is invalid."""


@dataclass(frozen=True)
class CustomProviderConfig:
    provider_id: str
    label: str
    base_url: str
    free_tier: bool = False
    local: bool = False
    supports_tools: bool = False


def normalize_provider_id(raw: str) -> str:
    provider_id = (raw or "").strip().lower()
    if not _ID_RE.fullmatch(provider_id):
        raise CustomProviderError(
            "Provider name must start with a letter and use only a-z, 0-9, - or _ (max 32)."
        )
    if provider_id in RESERVED_IDS:
        raise CustomProviderError(f"'{provider_id}' is reserved by Mia.")
    return provider_id


def validate_config(config: CustomProviderConfig) -> CustomProviderConfig:
    normalize_provider_id(config.provider_id)
    try:
        url = validate_provider_url(config.base_url, allow_private=config.local)
    except UnsafeProviderURL as exc:
        raise CustomProviderError(str(exc)) from exc
    label = (config.label or config.provider_id).strip()[:60] or config.provider_id
    return CustomProviderConfig(
        provider_id=config.provider_id,
        label=label,
        base_url=url,
        free_tier=bool(config.free_tier),
        local=bool(config.local),
        supports_tools=bool(config.supports_tools),
    )


def build_provider(config: CustomProviderConfig, api_key: str | None) -> OpenAICompatibleProvider:
    if not config.local and not (api_key or "").strip():
        raise CustomProviderError("An API key is required for this provider.")
    return OpenAICompatibleProvider(
        config.provider_id,
        config.base_url,
        api_key=(api_key or "").strip() or None,
        free_tier=config.free_tier,
        supports_tools=config.supports_tools,
        data_local=config.local,
        allow_private_url=config.local,
    )


class CustomProviderStore:
    """JSON file of non-secret provider settings; writes are atomic."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or Path(os.getenv("MIA_DATA_DIR", "./data")) / "mia-providers.json"

    def list(self) -> list[CustomProviderConfig]:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []
        items = raw.get("providers") if isinstance(raw, dict) else None
        configs: list[CustomProviderConfig] = []
        for entry in items if isinstance(items, list) else []:
            if not isinstance(entry, dict):
                continue
            try:
                configs.append(
                    validate_config(
                        CustomProviderConfig(
                            provider_id=str(entry.get("provider_id", "")),
                            label=str(entry.get("label", "")),
                            base_url=str(entry.get("base_url", "")),
                            free_tier=entry.get("free_tier") is True,
                            local=entry.get("local") is True,
                            supports_tools=entry.get("supports_tools") is True,
                        )
                    )
                )
            except CustomProviderError:
                continue  # a corrupted entry must not stop Mia from starting
        return configs

    def _write(self, configs: list[CustomProviderConfig]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps({"providers": [asdict(c) for c in configs]}, indent=2)
        fd, tmp = tempfile.mkstemp(dir=self.path.parent, suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(payload)
            os.replace(tmp, self.path)
        except BaseException:
            Path(tmp).unlink(missing_ok=True)
            raise

    def save(self, config: CustomProviderConfig) -> None:
        configs = [c for c in self.list() if c.provider_id != config.provider_id]
        if len(configs) >= MAX_PROVIDERS:
            raise CustomProviderError(f"At most {MAX_PROVIDERS} custom providers are supported.")
        configs.append(config)
        self._write(configs)

    def remove(self, provider_id: str) -> bool:
        configs = self.list()
        kept = [c for c in configs if c.provider_id != provider_id]
        if len(kept) == len(configs):
            return False
        self._write(kept)
        return True


def register_saved_providers(
    registry: ProviderRegistry, credentials: Any, store: CustomProviderStore | None = None
) -> list[str]:
    """Register every saved provider that still has its key. Never raises for one bad entry."""
    registered: list[str] = []
    for config in (store or CustomProviderStore()).list():
        if config.provider_id in registry.ids():
            continue
        try:
            key = credentials.get(config.provider_id)
            registry.register(build_provider(config, key))
            registered.append(config.provider_id)
        except (CustomProviderError, ValueError, RuntimeError):
            continue
    return registered
