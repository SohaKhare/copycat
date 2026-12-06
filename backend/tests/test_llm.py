import sys
import types

import pytest

from backend.ai import llm
from backend.ai import providers as pv


class FakeImage:
    mode = "RGB"

    def convert(self, _):
        return self

    def save(self, buffer, format, quality):
        buffer.write(b"jpegbytes")


def _add(kind, **kw):
    kw.setdefault("key", "sk-test-1234567890")
    return pv.add_provider(pv.build_provider(kind, kw.get("model", ""), kw["key"], kw.get("base", "")))


@pytest.fixture
def fake_gemini(monkeypatch):
    """Stand-in for backend.ai.gemini_client (the real one needs google-genai)."""

    calls = []
    module = types.ModuleType("backend.ai.gemini_client")

    def gemini_generate(api_key, model, contents, config=None):
        calls.append((api_key, model, config))
        if getattr(module, "fail", None):
            raise module.fail
        return llm.LLMResponse(text="from-gemini")

    module.gemini_generate = gemini_generate
    module.calls = calls
    monkeypatch.setitem(sys.modules, "backend.ai.gemini_client", module)
    return module


@pytest.fixture
def fake_litellm(monkeypatch):
    calls = []

    def generate(provider, messages):
        calls.append((provider.kind, messages))
        if provider.kind in getattr(generate, "failing", ()):
            raise RuntimeError("boom")
        return llm.LLMResponse(text=f"from-{provider.kind}")

    generate.calls = calls
    monkeypatch.setattr(llm, "_litellm_generate", generate)
    return generate


# --- to_messages ---------------------------------------------------------


def test_text_becomes_single_message():
    assert llm.to_messages("hi") == [{"role": "user", "content": "hi"}]
    assert llm.to_messages(["a", "b"]) == [{"role": "user", "content": "a\nb"}]


def test_images_become_image_url_parts():
    msgs = llm.to_messages(["describe", FakeImage()])
    parts = msgs[0]["content"]
    assert parts[0] == {"type": "text", "text": "describe"}
    assert parts[1]["image_url"]["url"].startswith("data:image/jpeg;base64,")


def test_unsupported_parts_return_none():
    assert llm.to_messages(["x", object()]) is None
    assert llm.to_messages([]) is None


# --- routing & failover --------------------------------------------------


def test_no_providers_raises_helpful_error():
    with pytest.raises(llm.LLMUnavailableError, match="Settings"):
        llm.call_llm(model="m", contents="hi")


def test_first_provider_wins(fake_litellm, fake_gemini):
    _add("openai")
    _add("anthropic")
    assert llm.call_llm(model="m", contents="hi").text == "from-openai"
    assert len(fake_litellm.calls) == 1


def test_fails_over_to_next_provider(fake_litellm, fake_gemini):
    fake_litellm.failing = ("openai",)
    _add("openai")
    _add("anthropic")
    assert llm.call_llm(model="m", contents="hi").text == "from-anthropic"


def test_gemini_provider_uses_native_client_and_its_model(fake_gemini):
    _add("gemini", model="gemini-custom", key="gkey-1234567890")
    assert llm.call_llm(model="caller-model", contents="hi").text == "from-gemini"
    assert fake_gemini.calls == [("gkey-1234567890", "gemini-custom", None)]


def test_config_calls_keep_caller_model_and_skip_non_gemini(fake_gemini, fake_litellm):
    _add("openai")
    _add("gemini", model="gemini-custom", key="gkey-1234567890")
    cfg = object()
    llm.call_llm(model="tts-model", contents="speak", config=cfg)
    assert fake_gemini.calls == [("gkey-1234567890", "tts-model", cfg)]
    assert fake_litellm.calls == []


def test_audio_only_providers_error_clearly(fake_litellm, fake_gemini):
    _add("anthropic")
    with pytest.raises(llm.LLMUnavailableError, match="audio and speech"):
        llm.call_llm(model="m", contents=["transcribe", object()])


def test_all_failed_reports_each_provider(fake_litellm, fake_gemini):
    fake_litellm.failing = ("openai", "anthropic")
    _add("openai")
    _add("anthropic")
    with pytest.raises(llm.LLMUnavailableError) as info:
        llm.call_llm(model="m", contents="hi")
    assert info.value.status == 503
    assert "OpenAI" in str(info.value) and "Anthropic" in str(info.value)


def test_all_rate_limited_reports_429(monkeypatch):
    class RateLimited(Exception):
        code = 429

    def generate(provider, messages):
        raise RateLimited("slow down")

    monkeypatch.setattr(llm, "_litellm_generate", generate)
    _add("openai")
    with pytest.raises(llm.LLMUnavailableError) as info:
        llm.call_llm(model="m", contents="hi")
    assert info.value.status == 429


def test_api_keys_never_appear_in_errors(fake_litellm, fake_gemini):
    fake_litellm.failing = ("openai",)
    _add("openai", key="sk-super-secret-key")
    with pytest.raises(llm.LLMUnavailableError) as info:
        llm.call_llm(model="m", contents="hi")
    assert "sk-super-secret-key" not in str(info.value)


# --- capability warnings -------------------------------------------------


def test_failure_hint_for_vision_models(fake_gemini, monkeypatch):
    def generate(provider, messages):
        raise RuntimeError("400 BadRequest: this model does not support image input")

    monkeypatch.setattr(llm, "_litellm_generate", generate)
    _add("openai")
    with pytest.raises(llm.LLMUnavailableError, match="vision-capable"):
        llm.call_llm(model="m", contents=["look", FakeImage()])


def test_failure_hint_for_tool_calling(monkeypatch):
    err = RuntimeError("400: model does not support tools / function calling")
    assert "tool-capable" in llm.capability_hint(err, sent_images=False)


def test_no_hint_for_ordinary_errors():
    assert llm.capability_hint(RuntimeError("connection reset"), sent_images=True) == ""
    assert llm.capability_hint(RuntimeError("401 invalid api key"), sent_images=True) == ""


def test_no_image_hint_when_no_images_sent():
    err = RuntimeError("400 does not support image input")
    assert llm.capability_hint(err, sent_images=False) == ""


def test_capability_warnings_use_registry(monkeypatch):
    fake = types.SimpleNamespace(
        model_cost={"openai/text-only": {}},
        supports_vision=lambda model: False,
        supports_function_calling=lambda model: False,
    )
    monkeypatch.setitem(sys.modules, "litellm", fake)
    provider = pv.build_provider("openai", "text-only", "sk-test-1234567890", "")
    warnings = llm.capability_warnings(provider)
    assert len(warnings) == 2 and "image" in warnings[0] and "tool" in warnings[1]


def test_unknown_models_get_no_warning(monkeypatch):
    fake = types.SimpleNamespace(
        model_cost={},
        supports_vision=lambda model: False,
        supports_function_calling=lambda model: False,
    )
    monkeypatch.setitem(sys.modules, "litellm", fake)
    provider = pv.build_provider("ollama", "brand-new", "", "http://localhost:11434")
    assert llm.capability_warnings(provider) == []


def test_capable_models_get_no_warning(monkeypatch):
    fake = types.SimpleNamespace(
        model_cost={"openai/gpt-4o": {}},
        supports_vision=lambda model: True,
        supports_function_calling=lambda model: True,
    )
    monkeypatch.setitem(sys.modules, "litellm", fake)
    provider = pv.build_provider("openai", "gpt-4o", "sk-test-1234567890", "")
    assert llm.capability_warnings(provider) == []
