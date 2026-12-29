"""Interrupting CopyCat is opt-in, and talked-over speech is never played."""

import asyncio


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
