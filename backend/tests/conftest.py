import importlib
import sys
import types

import pytest

from backend import env_config
from backend import workspace as workspace_module
from backend.ai import providers as providers_module

_KEY_VARS = (
    "GEMINI_API_KEY", "GEMINI_API_KEYS", "GEMINI_API_KEY_2", "GEMINI_API_KEY_3",
    "GROQ_API_KEY", "ANTHROPIC_API_KEY", "OPENAI_API_KEY", "MODEL_NAME",
)


@pytest.fixture(autouse=True)
def isolated_ai_config(tmp_path, monkeypatch):
    """No real .env, no real keys, and a throwaway provider store for every test."""

    monkeypatch.setattr(env_config, "_ENV_LOADED", True)
    for name in _KEY_VARS:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(providers_module, "_STORE", tmp_path / "providers.json")


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    """An isolated workspace: no saved setting, COPYCAT_WORKSPACE -> tmp dir."""

    ws = tmp_path / "ws"
    ws.mkdir()
    monkeypatch.setattr(workspace_module, "_SETTINGS_FILE", tmp_path / "settings.json")
    monkeypatch.setenv("COPYCAT_WORKSPACE", str(ws))
    return ws.resolve()


@pytest.fixture
def VoiceSession(monkeypatch):
    """The session class, importable without audio hardware or a database."""

    audio = types.ModuleType("pyaudio")
    audio.paInt16 = 8
    audio.PyAudio = lambda: object()
    db = types.ModuleType("backend.database.supabase")
    db.supabase = object()
    monkeypatch.setitem(sys.modules, "pyaudio", audio)
    monkeypatch.setitem(sys.modules, "backend.database.supabase", db)
    fresh = ("backend.storage.skills", "backend.storage.execution_history",
             "backend.voice.command_bridge", "backend.ai.orchestrator", "backend.voice.live_agent")
    for name in fresh:
        monkeypatch.delitem(sys.modules, name, raising=False)
    yield importlib.import_module("backend.voice.live_agent").VoiceSession
    for name in fresh:
        sys.modules.pop(name, None)
