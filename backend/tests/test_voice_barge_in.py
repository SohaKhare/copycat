"""Interrupting CopyCat is opt-in, and talked-over speech is never played."""

import asyncio
import importlib
import sys
import types

import pytest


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


def test_mic_is_closed_while_speaking_unless_opted_in(VoiceSession, monkeypatch):
    monkeypatch.delenv("VOICE_BARGE_IN", raising=False)
    session = VoiceSession()
    session.model_speaking = True
    assert not session.mic_open()

    monkeypatch.setenv("VOICE_BARGE_IN", "true")
    session = VoiceSession()
    session.model_speaking = True
    assert session.mic_open()


def test_pending_speech_is_dropped(VoiceSession):
    async def run():
        session = VoiceSession()
        session.audio_in_queue = asyncio.Queue()
        for chunk in (b"a", b"b"):
            session.audio_in_queue.put_nowait(chunk)
        session.drop_pending_audio()
        return session.audio_in_queue.empty()

    assert asyncio.run(run())
