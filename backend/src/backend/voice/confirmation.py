"""Spoken go-ahead for voice commands that change files.

A voice command is planned first. If the plan changes files, it is read out and
held until the user answers yes or no. The model asks for the go-ahead by
calling a tool, but a model can mishear or invent a "yes", so approval is also
checked here against what the user actually said since the plan was announced:
no clear yes in that transcript, no run. Cancelling needs no such check.

Kept free of audio dependencies so it can be tested without a microphone.
"""

from __future__ import annotations

import re
from typing import Callable

from backend import pending_runs
from backend.ai import plan_preview

VOICE_CHAT_ID = "voice"
MAX_SPOKEN_STEPS = 5

_YES = [
    "yes", "yeah", "yep", "yup", "sure", "ok", "okay", "go ahead", "do it",
    "run it", "please do", "go for it", "sounds good", "confirm", "proceed",
]
_NO = [
    "no", "nope", "don't", "dont", "do not", "stop", "cancel", "wait",
    "never", "not", "hold on", "actually",
]


def _has(words: list[str], text: str) -> bool:
    return any(re.search(rf"\b{re.escape(w)}\b", text) for w in words)


def is_clear_yes(text: str) -> bool:
    """True only for an unambiguous yes. Any negative word wins ("yes but wait")."""

    cleaned = re.sub(r"[^\w\s']", " ", text.lower())
    return _has(_YES, cleaned) and not _has(_NO, cleaned)


def has_no_word(text: str) -> bool:
    """True if the user said anything negative. Used to cancel, never to run."""

    return _has(_NO, re.sub(r"[^\w\s']", " ", text.lower()))


def spoken_plan(plans: list[dict]) -> str:
    """A short spoken description of described plans (see plan_preview.describe)."""

    sentences: list[str] = []
    for plan in plans:
        if plan.get("sites") or plan.get("notes"):
            line = f"For {plan['skill_name']}: I'll open " + (", ".join(plan.get("sites") or []) or "the web") + "."
            sentences.append(line)
            sentences.extend(f"Heads up: {note}" for note in plan.get("notes") or [])
            continue
        steps = [s for s in plan["steps"] if s["changes"]] or plan["steps"]
        parts = []
        for step in steps[:MAX_SPOKEN_STEPS]:
            text = (step.get("description") or step["action"].replace("_", " ")).rstrip(".")
            if step["action"] == "delete_to_trash":
                text += " (it goes to the trash, so it can be recovered)"
            parts.append(text)
        if len(steps) > MAX_SPOKEN_STEPS:
            parts.append(f"and {len(steps) - MAX_SPOKEN_STEPS} more steps")
        sentences.append(f"For {plan['skill_name']}: " + "; then ".join(parts) + ".")
        for warning in plan["warnings"]:
            sentences.append(f"Heads up, step {warning['step_number']}: {warning['message']}")
    sentences.append("Should I go ahead? Say yes to run it, or no to cancel.")
    return " ".join(sentences)


class VoiceConfirmation:
    """One voice session's pending plan and the words heard since it was announced."""

    def __init__(self, user_id: str | None, run_planned: Callable):
        self.user_id = user_id
        self._run_planned = run_planned
        self._token: str | None = None
        self._spoken = ""
        self._heard: list[str] = []

    @property
    def waiting(self) -> bool:
        return self._token is not None

    def hear(self, text: str) -> None:
        """Record something the user said (only matters while a plan is waiting)."""

        if self._token is not None:
            self._heard.append(text)

    def propose(self, command: str, outcome) -> str:
        """Hold a plan and return what to say aloud. Replaces any earlier plan."""

        self._drop()
        held = pending_runs.put(
            user_id=self.user_id,
            chat_id=VOICE_CHAT_ID,
            command=command,
            modality="voice",
            resolution=outcome.resolution,
            planned=outcome.planned,
        )
        self._token, self._heard = held.token, []
        self._spoken = spoken_plan([plan_preview.describe(p) for p in outcome.plans])
        return self._spoken

    def repeat(self) -> str:
        """The waiting plan again. Anything heard before this no longer counts."""

        self._heard = []
        return self._spoken

    def resolve(self, approve: bool) -> str:
        """Act on the model's yes/no. Blocking (runs the plan): call from a thread."""

        if self._token is None:
            return "There is nothing waiting for a go-ahead."

        if not approve:
            self._drop()
            return "Okay, I've cancelled it. Nothing was changed."

        if not is_clear_yes(" ".join(self._heard)):
            return (
                "I haven't heard a clear yes from the user yet. Ask them to say "
                "yes to run it or no to cancel, and wait for their answer."
            )

        held = pending_runs.take(self._token, user_id=self.user_id, chat_id=VOICE_CHAT_ID)
        self._token, self._heard = None, []
        if held is None:
            return "That plan expired. Please ask for it again."

        result = self._run_planned(
            command=held.command,
            modality="voice",
            user_id=self.user_id,
            resolution=held.resolution,
            planned=held.planned,
        )
        return result.reply.speakable or result.reply.text

    def _drop(self) -> None:
        if self._token is not None:
            pending_runs.discard(self._token, user_id=self.user_id, chat_id=VOICE_CHAT_ID)
        self._token, self._heard = None, []
