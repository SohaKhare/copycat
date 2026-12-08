"""Supabase magic-link auth: verify the bearer token and identify the caller.

The frontend signs users in with a Supabase magic link and sends the resulting
access token as ``Authorization: Bearer <jwt>``. We ask Supabase itself to
validate it (``auth.get_user``) instead of verifying the JWT locally. That
works for both legacy HS256 projects and newer asymmetric signing keys, and it
needs no extra secret beyond the ones already in ``.env``.

Auth is on by default. For a quick single-user run without Supabase Auth set
``AUTH_DISABLED=true``: every request is then treated as one anonymous local
user and nothing is scoped per user.
"""

from __future__ import annotations

import os
import threading
import time
from dataclasses import dataclass

from fastapi import HTTPException, Request

from backend.env_config import clean_env, ensure_env_loaded
from backend.logging_setup import log

# Paths that never need a token (health checks only; API docs are not
# routed through the app-level dependency).
PUBLIC_PATHS = frozenset({"/", "/health"})

_CACHE_TTL_SECONDS = 60.0
_CACHE_MAX_ENTRIES = 512


@dataclass(frozen=True)
class User:
    """The caller. ``id`` is None only when auth is disabled."""

    id: str | None
    email: str | None = None


ANONYMOUS = User(id=None)


class TokenRejected(Exception):
    """The token is missing, expired or otherwise not valid."""


class AuthUnavailable(Exception):
    """We could not reach Supabase to check the token (not the caller's fault)."""


def auth_disabled() -> bool:
    ensure_env_loaded()
    return clean_env(os.getenv("AUTH_DISABLED")).lower() in ("1", "true", "yes", "on")


# token -> (expires_at_monotonic, User). Avoids a Supabase round trip on every
# request; a token revoked during the TTL stays valid for at most that long.
_cache: dict[str, tuple[float, User]] = {}
_cache_lock = threading.Lock()


def _cache_get(token: str) -> User | None:
    with _cache_lock:
        hit = _cache.get(token)
        if hit is None:
            return None
        expires_at, user = hit
        if expires_at <= time.monotonic():
            del _cache[token]
            return None
        return user


def _cache_put(token: str, user: User) -> None:
    with _cache_lock:
        if len(_cache) >= _CACHE_MAX_ENTRIES:
            now = time.monotonic()
            for stale in [t for t, (exp, _) in _cache.items() if exp <= now]:
                del _cache[stale]
            if len(_cache) >= _CACHE_MAX_ENTRIES:
                _cache.clear()
        _cache[token] = (time.monotonic() + _CACHE_TTL_SECONDS, user)


def clear_cache() -> None:
    with _cache_lock:
        _cache.clear()


def _is_auth_error(error: Exception) -> bool:
    """True for Supabase's own 'bad token' errors (AuthApiError, AuthError, ...)."""

    return any(cls.__name__.startswith("Auth") for cls in type(error).__mro__)


def verify_token(token: str) -> User:
    """Ask Supabase who owns ``token``. Raises TokenRejected / AuthUnavailable."""

    cached = _cache_get(token)
    if cached is not None:
        return cached

    # Imported lazily so importing this module (and the tests) never needs
    # SUPABASE_URL / SUPABASE_SECRET_KEY.
    from backend.database.supabase import supabase

    try:
        response = supabase.auth.get_user(token)
    except Exception as error:  # noqa: BLE001 - classify below
        if _is_auth_error(error):
            raise TokenRejected(str(error)) from error
        raise AuthUnavailable(str(error)) from error

    supabase_user = getattr(response, "user", None)
    user_id = getattr(supabase_user, "id", None)
    if not user_id:
        raise TokenRejected("Token did not resolve to a user.")

    user = User(id=str(user_id), email=getattr(supabase_user, "email", None))
    _cache_put(token, user)
    return user


def _bearer_token(request: Request) -> str | None:
    header = request.headers.get("authorization", "")
    scheme, _, value = header.partition(" ")
    if scheme.lower() != "bearer" or not value.strip():
        return None
    return value.strip()


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(
        status_code=401,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def current_user(request: Request) -> User:
    """FastAPI dependency: the signed-in user, or 401.

    Registered on the whole app (see main.py), so every route is protected
    unless its path is in PUBLIC_PATHS. Endpoints that need the user's id
    declare ``user: User = Depends(current_user)`` too; FastAPI resolves the
    dependency once per request.
    """

    if request.url.path in PUBLIC_PATHS:
        return ANONYMOUS

    if auth_disabled():
        return ANONYMOUS

    token = _bearer_token(request)
    if token is None:
        raise _unauthorized("Sign in to use CopyCat.")

    try:
        return verify_token(token)
    except TokenRejected as error:
        log.info("auth: token rejected (%s)", error)
        raise _unauthorized("Your session has expired. Please sign in again.")
    except AuthUnavailable as error:
        log.error("auth: could not verify token: %s", error)
        raise HTTPException(
            status_code=503,
            detail="Could not reach the sign-in service. Try again shortly.",
        )
