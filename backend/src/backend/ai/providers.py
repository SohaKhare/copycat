"""
Bring-your-own-key AI providers.

A provider is (kind, model, api_key, optional base_url). Users add them in
Settings; they are saved to backend/.copycat/providers.json (chmod 600,
gitignored) and never returned over the API except as a masked hint.

Order matters: the first provider is the primary, later ones are failovers.
Saved providers come first, then providers seeded from backend/.env
(GEMINI_API_KEY..., GROQ_API_KEY, ANTHROPIC_API_KEY, OPENAI_API_KEY), so the
original env-only setup keeps working.

Non-Gemini providers are reached through LiteLLM, which accepts any
"<provider>/<model>" string, so adding a provider is mostly a preset.
"""

from __future__ import annotations

import json
import os
import uuid
from dataclasses import asdict, dataclass
from pathlib import Path

from backend.env_config import (
    clean_env,
    ensure_env_loaded,
    get_anthropic_api_key,
    get_gemini_api_keys,
    get_groq_api_key,
    get_groq_chat_model,
    get_openai_api_key,
)

_STORE = Path(__file__).resolve().parents[3] / ".copycat" / "providers.json"


@dataclass(frozen=True)
class Preset:
    kind: str
    label: str
    default_model: str
    needs_key: bool = True
    needs_base_url: bool = False
    litellm_prefix: str | None = None  # defaults to kind
    note: str = ""


PRESETS: dict[str, Preset] = {
    p.kind: p
    for p in (
        Preset("gemini", "Google Gemini", "gemini-3.1-flash-lite",
               note="Also enables voice transcription and spoken replies."),
        Preset("openai", "OpenAI", "gpt-4o-mini",
               note="Also enables voice transcription and spoken replies."),
        Preset("anthropic", "Anthropic Claude", "claude-sonnet-4-5"),
        Preset("groq", "Groq", "llama-3.3-70b-versatile",
               note="Also enables voice transcription (Whisper)."),
        Preset("openrouter", "OpenRouter", "openai/gpt-4o-mini"),
        Preset("mistral", "Mistral", "mistral-large-latest"),
        Preset("deepseek", "DeepSeek", "deepseek-chat"),
        Preset("xai", "xAI Grok", "grok-3-mini"),
        Preset("ollama", "Ollama (local)", "llama3.1", needs_key=False,
               needs_base_url=True, litellm_prefix="ollama_chat",
               note="Runs on your machine; use a model that supports tools for browser skills."),
        Preset("custom", "Custom (OpenAI-compatible)", "", needs_key=False,
               needs_base_url=True, litellm_prefix="openai",
               note="Any server exposing an OpenAI-style API (LM Studio, vLLM, Together, ...)."),
    )
}


class ProviderError(ValueError):
    """Invalid provider configuration."""


@dataclass
class Provider:
    id: str
    kind: str
    model: str
    api_key: str = ""
    base_url: str = ""
    source: str = "saved"  # "saved" | "env"

    @property
    def label(self) -> str:
        return PRESETS[self.kind].label if self.kind in PRESETS else self.kind

    def litellm_model(self) -> str:
        prefix = (PRESETS[self.kind].litellm_prefix or self.kind) if self.kind in PRESETS else self.kind
        return f"{prefix}/{self.model}"


def mask_key(key: str) -> str:
    if not key:
        return ""
    return f"…{key[-4:]}" if len(key) > 8 else "…"


def public_view(provider: Provider, *, primary: bool) -> dict:
    return {
        "id": provider.id,
        "kind": provider.kind,
        "label": provider.label,
        "model": provider.model,
        "base_url": provider.base_url,
        "key_hint": mask_key(provider.api_key),
        "source": provider.source,
        "primary": primary,
    }


def preset_view() -> list[dict]:
    return [
        {
            "kind": p.kind,
            "label": p.label,
            "default_model": p.default_model,
            "needs_key": p.needs_key,
            "needs_base_url": p.needs_base_url,
            "note": p.note,
        }
        for p in PRESETS.values()
    ]


# --- persistence -----------------------------------------------------------


def _read_saved() -> list[Provider]:
    try:
        raw = json.loads(_STORE.read_text())
    except (OSError, ValueError):
        return []
    out = []
    for item in raw if isinstance(raw, list) else []:
        try:
            out.append(Provider(**{**item, "source": "saved"}))
        except TypeError:
            continue
    return out


def _write_saved(providers: list[Provider]) -> None:
    _STORE.parent.mkdir(parents=True, exist_ok=True)
    data = [
        {k: v for k, v in asdict(p).items() if k != "source"} for p in providers
    ]
    tmp = _STORE.with_suffix(".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as handle:
        json.dump(data, handle, indent=2)
    os.replace(tmp, _STORE)
    try:
        os.chmod(_STORE, 0o600)
    except OSError:
        pass


def _from_env() -> list[Provider]:
    ensure_env_loaded()
    found: list[Provider] = []
    for index, key in enumerate(get_gemini_api_keys(), 1):
        found.append(Provider(f"env-gemini-{index}", "gemini", PRESETS["gemini"].default_model, key, "", "env"))
    if get_groq_api_key():
        found.append(Provider("env-groq", "groq", get_groq_chat_model(), get_groq_api_key(), "", "env"))
    if get_anthropic_api_key():
        found.append(Provider("env-anthropic", "anthropic", PRESETS["anthropic"].default_model, get_anthropic_api_key(), "", "env"))
    if get_openai_api_key():
        found.append(Provider("env-openai", "openai", PRESETS["openai"].default_model, get_openai_api_key(), "", "env"))
    return found


def get_providers() -> list[Provider]:
    """Saved providers first (in saved order), then env-seeded, de-duplicated by key."""

    saved = _read_saved()
    seen = {(p.kind, p.api_key) for p in saved if p.api_key}
    env = [p for p in _from_env() if (p.kind, p.api_key) not in seen]
    return saved + env


def providers_of_kind(kind: str) -> list[Provider]:
    return [p for p in get_providers() if p.kind == kind]


# --- mutation --------------------------------------------------------------


def build_provider(kind: str, model: str, api_key: str, base_url: str) -> Provider:
    kind = (kind or "").strip().lower()
    if kind not in PRESETS:
        raise ProviderError(f"Unknown provider '{kind}'.")
    preset = PRESETS[kind]
    model = (model or "").strip() or preset.default_model
    api_key = clean_env(api_key)
    base_url = (base_url or "").strip().rstrip("/")

    if not model:
        raise ProviderError("Enter a model name.")
    if preset.needs_key and not api_key:
        raise ProviderError(f"{preset.label} needs an API key.")
    if preset.needs_base_url and not base_url:
        raise ProviderError(f"{preset.label} needs a base URL (e.g. http://localhost:11434).")
    if base_url and not base_url.startswith(("http://", "https://")):
        raise ProviderError("Base URL must start with http:// or https://.")

    return Provider(uuid.uuid4().hex[:12], kind, model, api_key, base_url)


def add_provider(provider: Provider) -> Provider:
    saved = _read_saved()
    saved.append(provider)
    _write_saved(saved)
    return provider


def remove_provider(provider_id: str) -> bool:
    saved = _read_saved()
    kept = [p for p in saved if p.id != provider_id]
    if len(kept) == len(saved):
        return False
    _write_saved(kept)
    return True


def make_primary(provider_id: str) -> bool:
    saved = _read_saved()
    match = [p for p in saved if p.id == provider_id]
    if not match:
        return False
    _write_saved(match + [p for p in saved if p.id != provider_id])
    return True
