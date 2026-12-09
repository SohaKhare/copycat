"""Held plans: single-use, scoped to one user and chat, and they expire."""

import pytest

from backend import pending_runs as pr


@pytest.fixture(autouse=True)
def _clean():
    pr.clear()
    yield
    pr.clear()


def hold(user="u1", chat="c1", **kw):
    return pr.put(user_id=user, chat_id=chat, command="sort", modality="text",
                  resolution=object(), planned=[], **kw)


def test_take_is_single_use():
    run = hold()
    assert pr.take(run.token, user_id="u1", chat_id="c1") is run
    assert pr.take(run.token, user_id="u1", chat_id="c1") is None


def test_another_user_cannot_claim_it_and_it_stays_available():
    run = hold()
    assert pr.take(run.token, user_id="u2", chat_id="c1") is None
    assert pr.take(run.token, user_id="u1", chat_id="c1") is run


def test_another_chat_cannot_claim_it():
    run = hold()
    assert pr.take(run.token, user_id="u1", chat_id="c2") is None


def test_unknown_token():
    assert pr.take("nope", user_id="u1", chat_id="c1") is None


def test_expired_plans_are_gone(monkeypatch):
    run = hold()
    run.created -= pr.TTL_SECONDS + 1
    assert pr.take(run.token, user_id="u1", chat_id="c1") is None


def test_discard_removes_it():
    run = hold()
    assert pr.discard(run.token, user_id="u1", chat_id="c1") is True
    assert pr.take(run.token, user_id="u1", chat_id="c1") is None
    assert pr.discard(run.token, user_id="u1", chat_id="c1") is False


def test_tokens_are_unique_and_unguessable():
    tokens = {hold().token for _ in range(50)}
    assert len(tokens) == 50 and all(len(t) >= 24 for t in tokens)


def test_one_user_cannot_hoard_memory():
    first = hold()
    others = [hold() for _ in range(pr.MAX_PER_USER)]
    assert pr.take(first.token, user_id="u1", chat_id="c1") is None  # oldest evicted
    assert pr.take(others[-1].token, user_id="u1", chat_id="c1") is not None
    other_user = hold(user="u2")
    assert pr.take(other_user.token, user_id="u2", chat_id="c1") is not None
