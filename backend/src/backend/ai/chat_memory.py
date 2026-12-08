"""Conversation context and memory for chats.

Every turn gets: what CopyCat remembers about the user (facts), a model-written
summary of older messages, and the recent messages verbatim. When enough older
messages pile up outside the 10-message window they are folded into the summary
(and any lasting facts are extracted) by one LLM call.

The pure helpers here (build_context, messages_to_compact, clean_facts, ...)
need no database or model, so they are unit-tested directly. Compaction is
best-effort: it never raises, because a failed summary must not fail a command.
"""

from __future__ import annotations

import json
import os
import re
import uuid
from datetime import datetime, timezone

from backend.logging_setup import log

WINDOW = 10            # newest messages always sent verbatim
COMPACT_BATCH = 6      # fold older messages once this many have piled up
MAX_FACTS = 30
MAX_FACT_CHARS = 200
MAX_MESSAGE_CHARS = 700  # per message in the prompt
TITLE_CHARS = 48

# Facts that look like secrets are dropped even if the model produced them.
_SECRET_WORDS = re.compile(
    r"password|passcode|passwd|api[\s_-]?key|secret|token|\bpin\b|cvv|"
    r"credit card|card number|ssn|social security|private key",
    re.IGNORECASE,
)
_LONG_NUMBER = re.compile(r"\d[\d\s-]{7,}\d")  # 9+ digits: card/ID-like numbers


def _model() -> str:
    return os.getenv("CHAT_MEMORY_MODEL") or os.getenv("RESOLVER_MODEL") or "gemini-3.1-flash-lite"


# --- titles ----------------------------------------------------------------


def make_title(text: str) -> str:
    """A short chat title from the first user message."""

    one_line = " ".join(text.split())
    if len(one_line) <= TITLE_CHARS:
        return one_line or "New chat"
    return one_line[: TITLE_CHARS - 1].rstrip() + "…"


# --- context ---------------------------------------------------------------


def _clip(text: str) -> str:
    text = text.strip()
    return text if len(text) <= MAX_MESSAGE_CHARS else text[:MAX_MESSAGE_CHARS] + "…"


def unsummarized(messages: list[dict], summarized_count: int) -> list[dict]:
    """Messages the stored summary does not cover yet."""

    return messages[max(summarized_count, 0):]


def build_context(
    *,
    summary: str | None,
    facts: list[dict],
    messages: list[dict],
    summarized_count: int,
) -> str:
    """Text injected into the resolver prompt. Empty string when there is nothing."""

    parts: list[str] = []

    fact_lines = [f"- {f['text']}" for f in facts if f.get("text")]
    if fact_lines:
        parts.append("Things CopyCat remembers about this user:\n" + "\n".join(fact_lines))

    if summary and summary.strip():
        parts.append("Summary of the earlier conversation:\n" + summary.strip())

    recent = unsummarized(messages, summarized_count)
    if recent:
        lines = []
        for message in recent:
            who = "User" if message.get("role") == "user" else "CopyCat"
            lines.append(f"{who}: {_clip(str(message.get('content', '')))}")
        parts.append("Recent messages (oldest first):\n" + "\n".join(lines))

    return "\n\n".join(parts)


# --- compaction ------------------------------------------------------------


def messages_to_compact(messages: list[dict], summarized_count: int) -> list[dict]:
    """The older messages to fold into the summary now (empty = not yet).

    Everything except the newest WINDOW messages is "older"; the part the
    summary already covers is skipped. Waits for COMPACT_BATCH of them so we
    make one model call per few turns, not one per turn.
    """

    older = messages[max(summarized_count, 0): max(len(messages) - WINDOW, 0)]
    return older if len(older) >= COMPACT_BATCH else []


def is_secret_like(text: str) -> bool:
    return bool(_SECRET_WORDS.search(text) or _LONG_NUMBER.search(text))


def clean_facts(raw: object) -> list[str]:
    """Validate model output: short single-line strings, no secrets, no repeats."""

    if not isinstance(raw, list):
        return []
    cleaned: list[str] = []
    seen: set[str] = set()
    for item in raw:
        if not isinstance(item, str):
            continue
        text = " ".join(item.split())
        if not text or len(text) > MAX_FACT_CHARS or is_secret_like(text):
            continue
        key = text.lower()
        if key in seen:
            continue
        seen.add(key)
        cleaned.append(text)
    return cleaned


def merge_facts(existing: list[dict], new_texts: list[str]) -> list[dict]:
    """Append new facts (case-insensitive de-dupe), keeping the newest MAX_FACTS."""

    known = {str(f.get("text", "")).lower() for f in existing}
    merged = list(existing)
    for text in new_texts:
        if text.lower() in known:
            continue
        known.add(text.lower())
        merged.append(
            {
                "id": uuid.uuid4().hex[:12],
                "text": text,
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
        )
    return merged[-MAX_FACTS:]


def _compaction_prompt(summary: str | None, facts: list[dict], older: list[dict]) -> str:
    transcript = "\n".join(
        f"{'User' if m.get('role') == 'user' else 'CopyCat'}: {_clip(str(m.get('content', '')))}"
        for m in older
    )
    known = "\n".join(f"- {f['text']}" for f in facts if f.get("text")) or "(none)"
    return f"""You maintain the memory of CopyCat, an assistant that runs skills the user taught it.

Existing summary of the conversation so far:
{summary.strip() if summary and summary.strip() else "(none)"}

Facts already remembered about the user:
{known}

New messages to fold in:
{transcript}

Return ONLY valid JSON:
{{
  "summary": "4-6 sentences: what the user wants, their preferences, and the outcome of recent runs. Keep anything still needed to understand follow-ups like 'do the same for the other one'.",
  "facts": ["short, lasting facts about the user worth remembering across chats, e.g. 'Prefers PDFs saved in Semester/Notes' or 'Name is Priya'"]
}}

Rules for facts: only things the user stated or clearly implied; one per string; under {MAX_FACT_CHARS} characters; no one-off task details. NEVER include passwords, PINs, API keys, tokens, card or ID numbers, or any secret. Return an empty list if there is nothing lasting. Do not repeat facts already remembered."""


def compact_chat(chat: dict, messages: list[dict], *, user_id: str | None) -> bool:
    """Fold older messages into the chat summary and extract facts.

    Returns True if the chat was updated. Never raises.
    """

    try:
        # Imported here so the pure helpers above import without Supabase set up.
        from backend.ai.gemini_client import call_gemini
        from backend.ai.skill_resolver import clean_json_response
        from backend.storage.chats import update_chat
        from backend.storage.profile import get_facts, save_facts

        summarized = int(chat.get("summarized_count") or 0)
        older = messages_to_compact(messages, summarized)
        if not older:
            return False

        facts = get_facts(user_id=user_id)
        prompt = _compaction_prompt(chat.get("compacted_summary"), facts, older)
        response = call_gemini(model=_model(), contents=prompt)
        result = json.loads(clean_json_response(response.text))

        summary = result.get("summary")
        if not isinstance(summary, str) or not summary.strip():
            return False

        new_facts = clean_facts(result.get("facts"))
        if new_facts:
            save_facts(merge_facts(facts, new_facts), user_id=user_id)

        update_chat(
            str(chat["id"]),
            {
                "compacted_summary": summary.strip(),
                "summarized_count": summarized + len(older),
            },
            user_id=user_id,
        )
        return True
    except Exception:  # noqa: BLE001 - memory is best-effort
        log.exception("chat compaction failed (chat=%s); will retry next turn", chat.get("id"))
        return False
