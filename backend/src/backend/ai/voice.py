"""
Gemini voice I/O for the web command path.

Three discrete, stateless calls (no Gemini Live / websockets here - that's the
desktop experiment in voice/live_agent.py):

  transcribe_command  - mic audio  -> the user's command text
  summarize_for_speech - full result message -> one short spoken sentence
  synthesize_speech   - text -> WAV bytes (Gemini TTS returns raw PCM; we wrap it)

Model ids are env-overridable so a wrong default is a one-line .env fix rather
than a code change.
"""

import io
import os
import wave

from dotenv import load_dotenv
from google.genai import types

from backend.ai.gemini_client import call_gemini
from backend.ai.groq_client import transcribe_with_groq
from backend.ai.providers import get_providers
from backend.logging_setup import log

load_dotenv()

STT_MODEL = os.getenv("STT_MODEL", "gemini-flash-latest")
TTS_MODEL = os.getenv("TTS_MODEL", "gemini-2.5-flash-preview-tts")
TTS_VOICE = os.getenv("TTS_VOICE", "Kore")
SPEAKABLE_MODEL = os.getenv("SPEAKABLE_MODEL", "gemini-3.1-flash-lite")

# Gemini TTS output is raw signed 16-bit little-endian PCM, mono, 24 kHz.
_TTS_SAMPLE_RATE = 24000


def _transcribe_openai(provider, audio: bytes, mime_type: str) -> str:
    import litellm

    extension = "webm" if "webm" in mime_type else "mp3" if "mp3" in mime_type or "mpeg" in mime_type else "wav"
    response = litellm.transcription(
        model="openai/whisper-1",
        file=(f"audio.{extension}", audio),
        api_key=provider.api_key,
        api_base=provider.base_url or None,
    )
    return (getattr(response, "text", "") or "").strip()


def transcribe_command(audio: bytes, mime_type: str) -> str:
    """
    Transcribe a spoken command. Returns the words spoken, nothing else.

    Tries Groq Whisper and OpenAI Whisper providers first (cheap, fast), then
    Gemini. Providers without a speech-to-text API are skipped.
    """

    for provider in get_providers():
        try:
            if provider.kind == "groq":
                return transcribe_with_groq(audio, mime_type, api_key=provider.api_key)
            if provider.kind == "openai":
                return _transcribe_openai(provider, audio, mime_type)
        except Exception:
            log.exception("%s speech-to-text failed; trying next provider", provider.label)

    response = call_gemini(
        model=STT_MODEL,
        contents=[
            (
                "Transcribe this voice command exactly. Return only the words "
                "spoken - no preamble, no quotes, no notes about punctuation."
            ),
            types.Part.from_bytes(data=audio, mime_type=mime_type),
        ],
    )

    return (response.text or "").strip()


def summarize_for_speech(text: str) -> str:
    """Compress a result message into one sentence a voice assistant would say."""

    response = call_gemini(
        model=SPEAKABLE_MODEL,
        contents=(
            "Rewrite this assistant result as ONE short, natural sentence to be "
            "read aloud by a voice assistant. No markdown, no lists, no emoji.\n\n"
            + text
        ),
    )

    return (response.text or text).strip()


def _speak_openai(provider, text: str) -> tuple[bytes, str]:
    import litellm

    response = litellm.speech(
        model="openai/tts-1",
        voice="alloy",
        input=text,
        api_key=provider.api_key,
        api_base=provider.base_url or None,
    )
    return response.content, "audio/mpeg"


def synthesize_speech(text: str) -> tuple[bytes, str]:
    """Text -> (audio_bytes, mime). Gemini TTS (WAV) or OpenAI TTS (MP3)."""

    providers = get_providers()
    errors: list[str] = []

    if any(p.kind == "gemini" for p in providers):
        try:
            return _speak_gemini(text)
        except Exception as error:
            log.warning("Gemini TTS failed: %s", error)
            errors.append(str(error))

    for provider in providers:
        if provider.kind == "openai":
            try:
                return _speak_openai(provider, text)
            except Exception as error:
                log.warning("OpenAI TTS failed: %s", error)
                errors.append(str(error))

    raise ValueError(
        "No configured provider can speak replies (needs Gemini or OpenAI). "
        + "; ".join(errors)
    )


def _speak_gemini(text: str) -> tuple[bytes, str]:
    response = call_gemini(
        model=TTS_MODEL,
        contents=text,
        config=types.GenerateContentConfig(
            response_modalities=["AUDIO"],
            speech_config=types.SpeechConfig(
                voice_config=types.VoiceConfig(
                    prebuilt_voice_config=types.PrebuiltVoiceConfig(
                        voice_name=TTS_VOICE
                    )
                )
            ),
        ),
    )

    pcm = response.candidates[0].content.parts[0].inline_data.data

    return _pcm_to_wav(pcm), "audio/wav"


def _pcm_to_wav(pcm: bytes) -> bytes:
    buffer = io.BytesIO()

    with wave.open(buffer, "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(_TTS_SAMPLE_RATE)
        wav_file.writeframes(pcm)

    return buffer.getvalue()
