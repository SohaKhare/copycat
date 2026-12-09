"""Plans waiting for the user's go-ahead.

A preview plans a command but does not run it. The plan is held here so that
"Run it" executes exactly what the user saw, with no second planning call that
could come out differently. Held in memory only, scoped to one user and chat,
single-use, and expired after a short time: a restart simply means "ask again".
"""

from __future__ import annotations

import secrets
import threading
import time
from dataclasses import dataclass, field
from typing import Any

TTL_SECONDS = 15 * 60
MAX_PER_USER = 20


@dataclass
class PendingRun:
    token: str
    user_id: str | None
    chat_id: str
    command: str
    modality: str
    resolution: Any  # ResolveSkillsResult
    planned: list  # list of orchestrator._PlannedSkill
    created: float = field(default_factory=time.monotonic)


_lock = threading.Lock()
_pending: dict[str, PendingRun] = {}


def _purge(now: float) -> None:
    for token in [t for t, p in _pending.items() if now - p.created > TTL_SECONDS]:
        del _pending[token]


def put(*, user_id, chat_id, command, modality, resolution, planned) -> PendingRun:
    now = time.monotonic()
    run = PendingRun(
        token=secrets.token_urlsafe(24),
        user_id=user_id,
        chat_id=chat_id,
        command=command,
        modality=modality,
        resolution=resolution,
        planned=planned,
        created=now,
    )
    with _lock:
        _purge(now)
        mine = sorted((p for p in _pending.values() if p.user_id == user_id), key=lambda p: p.created)
        for old in mine[: max(0, len(mine) - MAX_PER_USER + 1)]:
            _pending.pop(old.token, None)
        _pending[run.token] = run
    return run


def take(token: str, *, user_id, chat_id) -> PendingRun | None:
    """Claim a pending run (single use). None if unknown, expired or not theirs."""

    with _lock:
        _purge(time.monotonic())
        run = _pending.get(token)
        if run is None or run.user_id != user_id or run.chat_id != chat_id:
            return None
        del _pending[token]
        return run


def discard(token: str, *, user_id, chat_id) -> bool:
    return take(token, user_id=user_id, chat_id=chat_id) is not None


def clear() -> None:
    with _lock:
        _pending.clear()
