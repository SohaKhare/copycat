"""A dropped voice call reconnects without losing or approving anything."""

import asyncio
import contextlib
from types import SimpleNamespace

import pytest


class Connection:
    def __init__(self):
        self.texts, self.tool_replies = [], []

    async def send_realtime_input(self, **kwargs):
        self.texts.append(kwargs.get("text"))

    async def send_tool_response(self, **kwargs):
        self.tool_replies.append(kwargs)


class Client:
    """Each connect() takes the next outcome: an error to raise, or a connection."""

    def __init__(self, *outcomes):
        self.outcomes, self.handles = list(outcomes), []
        self.aio = SimpleNamespace(live=self)

    @contextlib.asynccontextmanager
    async def connect(self, *, model, config):
        self.handles.append(config.session_resumption.handle)
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, BaseException):
            raise outcome
        yield outcome


class Stop(Exception):
    pass


def _call(session, client, pumps, monkeypatch):
    """Run the reconnect loop, with each connection doing the next scripted thing."""

    pumps = list(pumps)

    async def pump():
        await pumps.pop(0)(session)

    async def no_wait(_):
        pass

    async def run():
        session.out_queue = asyncio.Queue()
        session.audio_in_queue = asyncio.Queue()
        monkeypatch.setattr(session, "_pump", pump)
        monkeypatch.setattr(asyncio, "sleep", no_wait)
        await session._stay_connected(client)

    asyncio.run(run())


async def _drop(session):
    session._received = True
    session._handle = "abc"
    raise OSError("network gone")


async def _stop(session):
    raise Stop


def test_drop_resumes_with_the_handle_and_says_so(VoiceSession, monkeypatch):
    second = Connection()
    client = Client(Connection(), second)
    with pytest.raises(Stop):
        _call(VoiceSession(), client, [_drop, _stop], monkeypatch)
    assert client.handles == [None, "abc"]
    assert "dropped" in second.texts[0]


def test_planned_move_is_silent(VoiceSession, monkeypatch):
    async def go_away(session):
        session._leaving = True

    second = Connection()
    with pytest.raises(Stop):
        _call(VoiceSession(), Client(Connection(), second), [go_away, _stop], monkeypatch)
    assert second.texts == []


def test_first_connection_failure_is_not_retried(VoiceSession, monkeypatch):
    client = Client(OSError("bad key"))
    with pytest.raises(OSError):
        _call(VoiceSession(), client, [], monkeypatch)
    assert len(client.handles) == 1


def test_gives_up_and_forgets_a_refused_handle(VoiceSession, monkeypatch):
    client = Client(Connection(), *[OSError("still down")] * 10)
    with pytest.raises(OSError):
        _call(VoiceSession(), client, [_drop], monkeypatch)
    assert len(client.handles) == 6
    assert client.handles[1] == "abc" and client.handles[-1] is None


def test_waiting_plan_needs_a_new_yes(VoiceSession, monkeypatch):
    session = VoiceSession()
    session.confirmation._token = "held"
    session.confirmation._spoken = "For Tidy: create a folder. Should I go ahead?"
    session.confirmation.hear("yes")
    second = Connection()
    with pytest.raises(Stop):
        _call(session, Client(Connection(), second), [_drop, _stop], monkeypatch)
    assert "create a folder" in second.texts[0]
    assert "clear yes" in session.confirmation.resolve(True)


def test_result_of_a_task_that_outlived_the_call_is_spoken(VoiceSession):
    session = VoiceSession()
    old, new = Connection(), Connection()
    session.session = new
    asyncio.run(session._reply(old, SimpleNamespace(id="1", name="run_command"), {"result": "Folder made."}))
    assert not old.tool_replies and "Folder made." in new.texts[0]
