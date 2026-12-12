"""A safety net for a live model that sometimes talks instead of acting.

The Gemini Live model is asked to call tools (run_command, confirm_pending_run),
but in practice it sometimes says "Sure, I'll do that" and never calls anything,
or hears the user say yes to a plan and never confirms it. Testing showed this
happens on roughly one turn in four, so it cannot be fixed with prompting alone.

At the end of each model turn that made no tool call, the guard looks at what
the user said since the last tool call and decides:

  * a plan is waiting and the user said a clear yes  -> approve it ourselves
  * a plan is waiting and the user said no or hedged -> cancel it (the safe side)
  * nothing is waiting and the model claimed to be doing something without
    calling a tool                                   -> nudge it once

Approving here is no weaker than the model approving: VoiceConfirmation only
runs a plan after a clear yes in the user's own transcript either way.

Pure logic, no audio or network, so it can be tested without a microphone.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Protocol

from backend.voice.confirmation import has_no_word, is_clear_yes

# Phrases that mean "I am doing it" when no tool was called to do it.
_CLAIM = re.compile(
    r"\b("
    r"on it|right away|one moment|working on (it|that)|another try|"
    r"i'll (make|do|run|create|get|try|give|start|take care|move|rename|set)|"
    r"i am (running|creating|making|working|doing|trying|moving|renaming)|"
    r"i'm (running|creating|making|working|doing|trying|moving|renaming|on)|"
    r"let me (do|run|make|try|create)|running|creating|making that"
    r")\b",
    re.IGNORECASE,
)


class _Waiting(Protocol):
    @property
    def waiting(self) -> bool: ...


@dataclass(frozen=True)
class Decision:
    kind: str  # "approve" | "cancel" | "nudge"
    utterance: str


def claims_action(model_said: str) -> bool:
    return bool(_CLAIM.search(model_said.replace("’", "'")))


class TurnGuard:
    def __init__(self, confirmation: _Waiting):
        self._confirmation = confirmation
        self._said: list[str] = []
        self._nudged = False

    def heard(self, text: str) -> None:
        """Something the user said (a transcript chunk)."""

        if text.strip():
            self._said.append(text.strip())

    def tool_called(self) -> None:
        """The model called a tool, so whatever the user said was acted on."""

        self._said = []
        self._nudged = False

    def decide(self, model_said: str) -> Decision | None:
        """Call when a model turn ends with no tool call."""

        utterance = " ".join(self._said).strip()
        if not utterance:
            return None

        if self._confirmation.waiting:
            if is_clear_yes(utterance):
                return Decision("approve", utterance)
            if has_no_word(utterance):
                return Decision("cancel", utterance)
            return None  # unclear: let the model ask again

        if not self._nudged and claims_action(model_said):
            self._nudged = True
            return Decision("nudge", utterance)
        return None
