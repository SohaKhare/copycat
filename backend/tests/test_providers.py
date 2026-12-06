import json
import os
import stat

import pytest

from backend.ai import providers as pv


def _add(kind="openai", model="", key="sk-test-1234567890", base=""):
    return pv.add_provider(pv.build_provider(kind, model, key, base))


def test_no_providers_by_default():
    assert pv.get_providers() == []


def test_env_keys_seed_providers(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "g1")
    monkeypatch.setenv("GEMINI_API_KEY_2", "g2")
    monkeypatch.setenv("GROQ_API_KEY", "gq")
    kinds = [(p.kind, p.source) for p in pv.get_providers()]
    assert kinds == [("gemini", "env"), ("gemini", "env"), ("groq", "env")]


def test_saved_providers_come_before_env(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "g1")
    saved = _add("anthropic", key="sk-ant-abcdefgh")
    providers = pv.get_providers()
    assert providers[0].id == saved.id and providers[1].source == "env"


def test_saved_key_is_not_duplicated_by_env(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-same-key-123456")
    _add("openai", key="sk-same-key-123456")
    assert [p.source for p in pv.get_providers()] == ["saved"]


def test_default_model_from_preset():
    assert _add("groq").model == pv.PRESETS["groq"].default_model


def test_litellm_model_strings():
    assert _add("openai", "gpt-4o").litellm_model() == "openai/gpt-4o"
    assert _add("ollama", "llama3.1", "", "http://localhost:11434").litellm_model() == "ollama_chat/llama3.1"
    assert _add("custom", "my-model", "", "http://localhost:1234/v1").litellm_model() == "openai/my-model"
    assert _add("openrouter", "anthropic/claude-3.5-sonnet").litellm_model() == "openrouter/anthropic/claude-3.5-sonnet"


@pytest.mark.parametrize(
    "kind,model,key,base",
    [
        ("nope", "m", "k", ""),            # unknown kind
        ("openai", "", "", ""),            # missing key
        ("ollama", "llama3", "", ""),      # missing base url
        ("custom", "", "", "http://x"),    # missing model (no default)
        ("custom", "m", "", "ftp://x"),    # bad scheme
    ],
)
def test_build_rejects_bad_config(kind, model, key, base):
    with pytest.raises(pv.ProviderError):
        pv.build_provider(kind, model, key, base)


def test_ollama_needs_no_key():
    assert pv.build_provider("ollama", "", "", "http://localhost:11434/").base_url == "http://localhost:11434"


def test_key_is_masked_in_public_view():
    view = pv.public_view(_add(key="sk-secret-abcd1234"), primary=True)
    assert view["key_hint"] == "…1234"
    assert "secret" not in json.dumps(view)


def test_store_file_is_private(tmp_path):
    _add()
    mode = stat.S_IMODE(os.stat(tmp_path / "providers.json").st_mode)
    assert mode == 0o600


def test_remove_and_make_primary():
    a, b = _add("openai"), _add("groq")
    assert pv.make_primary(b.id)
    assert [p.id for p in pv.get_providers()] == [b.id, a.id]
    assert pv.remove_provider(b.id)
    assert [p.id for p in pv.get_providers()] == [a.id]
    assert not pv.remove_provider("missing") and not pv.make_primary("missing")


def test_env_providers_cannot_be_removed(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "g1")
    assert not pv.remove_provider("env-gemini-1")


def test_corrupt_store_is_ignored(tmp_path):
    (tmp_path / "providers.json").write_text("{nope")
    assert pv.get_providers() == []
