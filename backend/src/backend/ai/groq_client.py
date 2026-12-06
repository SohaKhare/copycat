"""Groq Whisper speech-to-text (chat goes through LiteLLM; see ai/llm.py)."""

from __future__ import annotations

import httpx

from backend.env_config import get_groq_api_key
from backend.logging_setup import log

_STT_URL = "https://api.groq.com/openai/v1/audio/transcriptions"
_STT_MODEL = "whisper-large-v3"


def transcribe_with_groq(audio: bytes, mime_type: str, api_key: str | None = None) -> str:
    api_key = api_key or get_groq_api_key()
    if not api_key:
        raise ValueError("GROQ_API_KEY is not set.")

    extension = "wav"
    if "webm" in mime_type:
        extension = "webm"
    elif "mpeg" in mime_type or "mp3" in mime_type:
        extension = "mp3"

    log.info("Groq STT model=%s", _STT_MODEL)
    response = httpx.post(
        _STT_URL,
        headers={"Authorization": f"Bearer {api_key}"},
        data={"model": _STT_MODEL, "response_format": "text"},
        files={"file": (f"audio.{extension}", audio, mime_type or "audio/wav")},
        timeout=60.0,
    )
    response.raise_for_status()
    return response.text.strip()
