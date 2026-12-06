"""
Provider-agnostic text/vision completion with failover.

Gemini providers use the native google-genai client (multi-model fallback,
retry). Every other provider goes through LiteLLM. Requests the LiteLLM path
cannot express (raw audio parts, TTS/config objects) only use Gemini providers.
"""

from __future__ import annotations

import base64
import io
from dataclasses import dataclass

from backend.ai.providers import Provider, get_providers
from backend.logging_setup import log


@dataclass
class LLMResponse:
    text: str


class LLMUnavailableError(Exception):
    """Every configured provider failed. `status` is 429 (quota) or 503."""

    def __init__(self, message: str, status: int = 503):
        super().__init__(message)
        self.status = status


def _is_image(obj) -> bool:
    return hasattr(obj, "save") and hasattr(obj, "mode")


def _image_part(image) -> dict:
    buffer = io.BytesIO()
    image.convert("RGB").save(buffer, format="JPEG", quality=85)
    encoded = base64.b64encode(buffer.getvalue()).decode()
    return {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{encoded}"}}


def to_messages(contents) -> list[dict] | None:
    """Text + images -> OpenAI-style messages; None if any part is not expressible."""

    items = [contents] if isinstance(contents, str) else contents
    if not isinstance(items, list):
        return None

    parts: list[dict] = []
    for item in items:
        if isinstance(item, str):
            parts.append({"type": "text", "text": item})
        elif _is_image(item):
            parts.append(_image_part(item))
        elif isinstance(getattr(item, "text", None), str) and item.text:
            parts.append({"type": "text", "text": item.text})
        else:
            return None

    if not parts:
        return None
    if all(part["type"] == "text" for part in parts):
        return [{"role": "user", "content": "\n".join(p["text"] for p in parts)}]
    return [{"role": "user", "content": parts}]


def _litellm_generate(provider: Provider, messages: list[dict]) -> LLMResponse:
    import litellm

    response = litellm.completion(
        model=provider.litellm_model(),
        messages=messages,
        api_key=provider.api_key or None,
        api_base=provider.base_url or None,
        num_retries=2,
        timeout=90,
    )
    return LLMResponse(text=response.choices[0].message.content or "")


_VISION_HINTS = ("image", "vision", "multimodal", "multi-modal", "image_url", "modalit")
_TOOL_HINTS = ("tool", "function calling", "function_call")
_UNSUPPORTED_HINTS = ("not support", "unsupported", "does not accept", "invalid content", "cannot process")


def capability_hint(error: BaseException, *, sent_images: bool) -> str:
    """If an error looks like 'this model can't do X', say so in plain words."""

    text = str(error).lower()
    if not any(h in text for h in _UNSUPPORTED_HINTS + ("400", "bad request")):
        return ""
    if sent_images and any(h in text for h in _VISION_HINTS):
        return " [this model may not support images - choose a vision-capable model to teach from video]"
    if any(h in text for h in _TOOL_HINTS):
        return " [this model may not support tool calling - browser skills need a tool-capable model]"
    return ""


def capability_warnings(provider: Provider) -> list[str]:
    """
    Non-blocking warnings from LiteLLM's model registry. Unknown models (local
    or brand-new) produce no warning rather than a false alarm.
    """

    try:
        import litellm

        name = provider.litellm_model()
        warnings = []
        if litellm.supports_vision(model=name) is False and _known(name):
            warnings.append(
                "No image support: teaching from a video will skip this provider."
            )
        if litellm.supports_function_calling(model=name) is False and _known(name):
            warnings.append(
                "No tool-calling support: browser skills will not work if this is your primary provider."
            )
        return warnings
    except Exception:
        return []


def _known(model_name: str) -> bool:
    """True only if LiteLLM's registry actually knows this model."""

    try:
        import litellm

        return model_name in litellm.model_cost or model_name.split("/", 1)[-1] in litellm.model_cost
    except Exception:
        return False


def _short(error: BaseException) -> str:
    text = str(error).strip().splitlines()[0] if str(error).strip() else type(error).__name__
    return text[:300]


def call_llm(*, model: str | None = None, contents, config=None):
    """
    Run a completion on the first provider that works.

    `model` is the caller's preferred Gemini model (env-overridable per task);
    non-Gemini providers use their own configured model. A Gemini provider's
    configured model applies to plain text/image calls; TTS/audio calls
    (config or audio parts) keep the caller's model.
    """

    providers = get_providers()
    if not providers:
        raise LLMUnavailableError(
            "No AI provider is configured. Add one in Settings → AI providers "
            "(or set GEMINI_API_KEY in backend/.env).",
            status=503,
        )

    messages = to_messages(contents) if config is None else None
    plain = messages is not None
    has_images = plain and isinstance(messages[0]["content"], list) and any(
        part.get("type") == "image_url" for part in messages[0]["content"]
    )
    failures: list[str] = []
    all_quota = True

    for provider in providers:
        try:
            if provider.kind == "gemini":
                from backend.ai.gemini_client import gemini_generate

                chosen = (provider.model if plain and provider.model else None) or model
                return gemini_generate(provider.api_key, chosen, contents, config)

            if not plain:
                continue
            return _litellm_generate(provider, messages)
        except Exception as error:  # noqa: BLE001 - any provider failure triggers failover
            code = getattr(error, "code", None) or getattr(error, "status_code", None)
            if code != 429:
                all_quota = False
            failures.append(
                f"{provider.label} ({provider.model}): {_short(error)}"
                f"{capability_hint(error, sent_images=has_images)}"
            )
            log.warning("AI provider %s failed: %s", provider.label, _short(error))

    if not failures:
        raise LLMUnavailableError(
            "None of your AI providers can handle this request "
            "(audio and speech need Gemini, OpenAI or Groq).",
            status=503,
        )

    raise LLMUnavailableError(
        "Every configured AI provider failed. " + " | ".join(failures),
        status=429 if all_quota else 503,
    )


def verify_provider(provider: Provider) -> None:
    """Make one tiny call with this provider; raises on any failure."""

    messages = [{"role": "user", "content": "Reply with the single word: ok"}]

    if provider.kind == "gemini":
        from backend.ai.gemini_client import gemini_generate

        gemini_generate(provider.api_key, provider.model, messages[0]["content"])
        return

    _litellm_generate(provider, messages)
