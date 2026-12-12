"""Importing the voice module must not need a sound device.

CI runners and servers have no audio hardware, and backend.main imports the
voice module whether or not anyone uses voice. PyAudio() used to be created at
import time, which failed every test that imported main.
"""

import importlib
import sys
import types

import pytest


def test_import_does_not_open_an_audio_device(monkeypatch):
    import pyaudio

    def no_sound_card(*_args, **_kwargs):
        raise OSError(-9999, "Unanticipated host error")

    monkeypatch.setattr(pyaudio, "PyAudio", no_sound_card)
    # Importing the voice module reaches the Supabase client, which needs real
    # credentials; stub it as the other API tests do.
    stub = types.ModuleType("backend.database.supabase")
    stub.supabase = object()
    monkeypatch.setitem(sys.modules, "backend.database.supabase", stub)
    # delitem restores whatever was loaded before once the test is over.
    monkeypatch.delitem(sys.modules, "backend.voice.live_agent", raising=False)

    module = importlib.import_module("backend.voice.live_agent")

    assert module._pya is None
    # The error only surfaces if voice is actually used.
    with pytest.raises(OSError):
        module.get_pya()
    module.release_pya()  # nothing was opened, so this must be a no-op
