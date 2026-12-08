import sys
import types

import pytest

from backend.ai import gemini_client


def test_create_gemini_client_needs_a_gemini_key():
    with pytest.raises(ValueError, match="Gemini API key"):
        gemini_client.create_gemini_client()


def test_create_gemini_client_uses_first_gemini_provider(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "key-one")
    client = gemini_client.create_gemini_client()
    assert client._api_client.api_key == "key-one"


def test_live_agent_imports_without_any_key(monkeypatch):
    """Importing the voice module must not require a key or real audio hardware."""

    fake = types.ModuleType("pyaudio")
    fake.paInt16 = 8
    fake.PyAudio = lambda: object()
    monkeypatch.setitem(sys.modules, "pyaudio", fake)
    # command_bridge -> storage -> database.supabase needs real credentials.
    db = types.ModuleType("backend.database.supabase")
    db.supabase = object()
    monkeypatch.setitem(sys.modules, "backend.database.supabase", db)
    for name in ("backend.storage.skills", "backend.storage.execution_history",
                 "backend.voice.command_bridge", "backend.ai.orchestrator"):
        monkeypatch.delitem(sys.modules, name, raising=False)
    sys.modules.pop("backend.voice.live_agent", None)
    __import__("backend.voice.live_agent")
    sys.modules.pop("backend.voice.live_agent", None)
