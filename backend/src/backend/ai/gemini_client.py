"""
Single entry point for model calls: call_gemini().

Despite the name it is provider-agnostic. It delegates to ai.llm.call_llm,
which tries the user's configured providers in order (Settings -> AI providers,
plus keys from backend/.env): Gemini via google-genai, everything else via
LiteLLM. gemini_generate() is the Gemini-native leg with model fallback and
retry; it is also used directly for audio and TTS.
"""

from google import genai
from google.genai.errors import APIError, ClientError, ServerError

from backend.ai.retry import gemini_retry
from backend.logging_setup import log

_FALLBACK_MODELS = (
    "gemini-2.5-flash",
    "gemini-2.0-flash",
    "gemini-flash-latest",
)


def _error_code(error: BaseException) -> int | None:
    return getattr(error, "code", None)


def _should_failover(error: BaseException) -> bool:
    if not isinstance(error, (ClientError, ServerError, APIError)):
        return False
    return _error_code(error) in (429, 500, 502, 503, 504)


def _models_to_try(requested: str) -> list[str]:
    bare = requested.removeprefix("gemini/")
    models = [bare]
    for fallback in _FALLBACK_MODELS:
        if fallback not in models:
            models.append(fallback)
    return models


def gemini_generate(api_key: str, model: str, contents, config=None):
    """generate_content with one key; falls back across Gemini models when overloaded."""

    client = genai.Client(api_key=api_key)
    models = _models_to_try(model)
    last_error: BaseException | None = None

    for index, model_name in enumerate(models):
        call = gemini_retry(client.models.generate_content)
        kwargs = {"model": model_name, "contents": contents}
        if config is not None:
            kwargs["config"] = config
        try:
            return call(**kwargs)
        except (ClientError, ServerError, APIError) as error:
            last_error = error
            if _should_failover(error) and index < len(models) - 1:
                log.warning("Gemini %s on %s; trying next model", _error_code(error), model_name)
                continue
            raise

    assert last_error is not None
    raise last_error


def call_gemini(*, model: str, contents, config=None):
    """Run a completion on the first working configured provider."""

    from backend.ai.llm import call_llm

    return call_llm(model=model, contents=contents, config=config)


def create_gemini_client() -> genai.Client:
    """A Gemini client using the first configured Gemini key.

    Used by the Gemini Live voice session, which only works with Gemini.
    Raises ValueError (with a user-facing message) when no Gemini provider
    is configured, so other providers keep working without one.
    """

    from backend.ai.providers import providers_of_kind

    providers = [p for p in providers_of_kind("gemini") if p.api_key]
    if not providers:
        raise ValueError(
            "Voice conversations need a Gemini API key. "
            "Add a Gemini provider in Settings or set GEMINI_API_KEY in backend/.env."
        )
    return genai.Client(api_key=providers[0].api_key)
