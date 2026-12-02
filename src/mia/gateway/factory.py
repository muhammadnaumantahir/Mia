"""Build Mia's default provider registry from safe local configuration."""

from __future__ import annotations

import json
import math
import os
import re

from .credentials import CredentialStore, CredentialStoreUnavailable
from .custom_providers import register_saved_providers
from .gemini import GeminiProvider
from .providers import OllamaProvider, OpenAICompatibleProvider
from .registry import ProviderRegistry
from .urlpolicy import parse_timeout_seconds


def _flag(name: str) -> bool:
    return os.getenv(name, "false").strip().lower() == "true"


def _register_openai_compatible(
    registry: ProviderRegistry,
    provider_id: str,
    prefix: str,
    default_url: str | None,
    *,
    force_enabled: bool = False,
) -> None:
    """Register one OpenAI-compatible provider from MIA_<PREFIX>_* variables.

    Variables: ENABLED, BASE_URL, ROUTE_FREE, DATA_LOCAL, ENABLE_TOOL_CALLING,
    TIMEOUT_SECONDS, HEADERS (JSON object of non-secret headers). The API key
    comes only from the OS credential store entry named after the provider.
    Providers are not free and not local unless the owner says so.
    """
    env = f"MIA_{prefix}_"
    if not (force_enabled or _flag(env + "ENABLED")):
        return
    base_url = os.getenv(env + "BASE_URL", default_url or "").strip()
    if not base_url:
        raise RuntimeError(f"{provider_id} is enabled but {env}BASE_URL is not set.")
    secret = CredentialStore().get(provider_id)
    if not secret:
        raise RuntimeError(
            f"{provider_id} is enabled but no key is saved in the OS credential store. "
            f"Run: mia-credentials set {provider_id}"
        )
    headers: dict[str, str] | None = None
    raw_headers = os.getenv(env + "HEADERS", "").strip()
    if raw_headers:
        try:
            parsed = json.loads(raw_headers)
        except ValueError as exc:
            raise RuntimeError(f"{env}HEADERS must be a JSON object") from exc
        if not isinstance(parsed, dict):
            raise RuntimeError(f"{env}HEADERS must be a JSON object")
        headers = parsed
    registry.register(
        OpenAICompatibleProvider(
            provider_id,
            base_url,
            api_key=secret,
            timeout=parse_timeout_seconds(os.getenv(env + "TIMEOUT_SECONDS"), 90.0),
            free_tier=_flag(env + "ROUTE_FREE"),
            supports_tools=_flag(env + "ENABLE_TOOL_CALLING"),
            data_local=_flag(env + "DATA_LOCAL"),
            supports_json_schema=_flag(env + "ENABLE_JSON_SCHEMA"),
            extra_headers=headers,
        )
    )


def build_default_registry() -> ProviderRegistry:
    """Register local Ollama and explicitly configured direct provider adapters.

    Cloud endpoints are ordinary provider IDs configured through the generic
    OpenAI-compatible adapter. Mia does not launch or depend on gateway sidecars
    or external routing control planes.
    """
    registry = ProviderRegistry()
    ollama_url = os.getenv("MIA_OLLAMA_BASE_URL", "http://127.0.0.1:11434")
    ollama_tools = _flag("MIA_OLLAMA_ENABLE_TOOL_CALLING")
    registry.register(OllamaProvider(base_url=ollama_url, supports_tools=ollama_tools))

    # Gemini is enabled only after the owner saves a key in the OS credential store.
    # Missing optional credential support or a missing key simply leaves it disabled.
    try:
        credential_store = CredentialStore()
        gemini_key = credential_store.get("gemini")
        free_tier_confirmed = credential_store.get("gemini_free_tier_confirmed") == "true"
    except CredentialStoreUnavailable:
        gemini_key = None
    if gemini_key and free_tier_confirmed:
        registry.register(GeminiProvider(gemini_key))

    # Providers the owner added from the UI (non-secret settings in the data directory).
    try:
        register_saved_providers(registry, CredentialStore())
    except CredentialStoreUnavailable:
        pass

    # MIA_EXTRA_PROVIDERS=id1,id2 with MIA_PROVIDER_<ID>_* settings.
    # Mia owns discovery, selection, budgets and fallback for every endpoint.
    for raw_id in os.getenv("MIA_EXTRA_PROVIDERS", "").split(","):
        provider_id = raw_id.strip().lower()
        if not provider_id:
            continue
        if not re.fullmatch(r"[a-z][a-z0-9_-]{0,31}", provider_id) or provider_id in (
            "ollama",
            "freellmapi",
            "omniroute",
            "gemini",
        ):
            raise RuntimeError(f"Invalid or reserved extra provider id: {provider_id!r}")
        prefix = "PROVIDER_" + provider_id.upper().replace("-", "_")
        _register_openai_compatible(registry, provider_id, prefix, None, force_enabled=True)

    return registry


def paid_route_policy():
    """Return a budget policy; paid routes remain disabled unless explicitly enabled."""
    from .contracts import RoutePolicy

    enabled = os.getenv("MIA_ALLOW_PAID", "false").strip().lower() == "true"
    try:
        cap = float(os.getenv("MIA_MAX_REQUEST_SPEND_USD", "0"))
    except ValueError:
        return RoutePolicy(allow_paid=False, max_request_cost_usd=0.0)
    if not math.isfinite(cap) or cap < 0:
        return RoutePolicy(allow_paid=False, max_request_cost_usd=0.0)
    return RoutePolicy(allow_paid=enabled, max_request_cost_usd=cap)


def apply_daily_cap(policy, spent_today_usd: float | None):
    """Tighten a route policy by the remaining daily budget (MIA_MAX_DAILY_SPEND_USD).

    The daily cap is mandatory whenever paid routing is enabled. Missing,
    malformed, non-finite or negative caps, or an unusable ledger total, disable
    paid routing. Free and local routes are never affected.
    """
    from .contracts import RoutePolicy

    raw = os.getenv("MIA_MAX_DAILY_SPEND_USD", "").strip()
    if not policy.allow_paid:
        return policy
    if not raw:
        return RoutePolicy(allow_paid=False, max_request_cost_usd=0.0)
    try:
        cap = float(raw)
    except ValueError:
        return RoutePolicy(allow_paid=False, max_request_cost_usd=0.0)
    if (
        not math.isfinite(cap)
        or cap < 0
        or spent_today_usd is None
        or not math.isfinite(spent_today_usd)
        or spent_today_usd < 0
    ):
        return RoutePolicy(allow_paid=False, max_request_cost_usd=0.0)
    remaining = cap - spent_today_usd
    if remaining <= 0:
        return RoutePolicy(allow_paid=False, max_request_cost_usd=0.0)
    return RoutePolicy(
        allow_paid=True,
        max_request_cost_usd=min(policy.max_request_cost_usd, remaining),
    )


def apply_monthly_cap(policy, spent_month_usd: float | None):
    """Apply the mandatory UTC-calendar-month ceiling to paid inference.

    A missing, malformed or unsafe cap fails closed. Free/local routes are
    unaffected. The monthly ceiling is required whenever paid routing is enabled.
    """
    from .contracts import RoutePolicy

    if not policy.allow_paid:
        return policy
    raw = os.getenv("MIA_MAX_MONTHLY_SPEND_USD", "").strip()
    if not raw:
        return RoutePolicy(allow_paid=False, max_request_cost_usd=0.0)
    try:
        cap = float(raw)
    except ValueError:
        return RoutePolicy(allow_paid=False, max_request_cost_usd=0.0)
    if (
        not math.isfinite(cap)
        or cap < 0
        or spent_month_usd is None
        or not math.isfinite(spent_month_usd)
        or spent_month_usd < 0
    ):
        return RoutePolicy(allow_paid=False, max_request_cost_usd=0.0)
    remaining = cap - spent_month_usd
    if remaining <= 0:
        return RoutePolicy(allow_paid=False, max_request_cost_usd=0.0)
    return RoutePolicy(
        allow_paid=True,
        max_request_cost_usd=min(policy.max_request_cost_usd, remaining),
    )
