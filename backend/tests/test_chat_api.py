"""Chat + memory endpoints, end to end against an in-memory fake of Supabase.

The model/executor is replaced by a stub, so this checks the plumbing that
matters: scoping per user and per chat, context building, titles, "nothing is
saved when a run fails", and when compaction is scheduled.
"""

import itertools
import sys
import types
import uuid

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("google.adk", reason="backend.main needs the full backend dependencies")

from fastapi import HTTPException  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402


class _Table:
    def __init__(self, db, name):
        self.db, self.name = db, name
        self.op, self.payload = "select", None
        self.filters, self._order, self._limit = [], None, None

    # builders
    def select(self, *_):
        self.op = "select"
        return self

    def insert(self, data):
        self.op, self.payload = "insert", data
        return self

    def update(self, data):
        self.op, self.payload = "update", data
        return self

    def delete(self):
        self.op = "delete"
        return self

    def eq(self, column, value):
        self.filters.append((column, value))
        return self

    def is_(self, column, _null):
        self.filters.append((column, None))
        return self

    def order(self, column, desc=False):
        self._order = (column, desc)
        return self

    def limit(self, n):
        self._limit = n
        return self

    def _matches(self, row):
        return all(row.get(c) == v for c, v in self.filters)

    def execute(self):
        rows = self.db.tables.setdefault(self.name, [])
        if self.op == "insert":
            row = {"id": str(uuid.uuid4()), "created_at": next(self.db.clock), **self.payload}
            if self.name == "chats":
                row.setdefault("title", "New chat")
                row.setdefault("compacted_summary", None)
                row.setdefault("summarized_count", 0)
                row["updated_at"] = row["created_at"]
            rows.append(row)
            return types.SimpleNamespace(data=[dict(row)])
        matched = [r for r in rows if self._matches(r)]
        if self.op == "update":
            for row in matched:
                row.update(self.payload)
            return types.SimpleNamespace(data=[dict(r) for r in matched])
        if self.op == "delete":
            for row in matched:
                rows.remove(row)
                if self.name == "chats":
                    msgs = self.db.tables.get("chat_messages", [])
                    msgs[:] = [m for m in msgs if m["chat_id"] != row["id"]]
            return types.SimpleNamespace(data=[dict(r) for r in matched])
        out = [dict(r) for r in matched]
        if self._order:
            column, desc = self._order
            out.sort(key=lambda r: r[column], reverse=desc)
        if self._limit:
            out = out[: self._limit]
        return types.SimpleNamespace(data=out)


class FakeSupabase:
    def __init__(self):
        self.tables = {}
        self.clock = (f"2026-01-01T00:00:{n:06d}" for n in itertools.count())

    def table(self, name):
        return _Table(self, name)


@pytest.fixture(scope="module")
def fake_db():
    return FakeSupabase()


@pytest.fixture(scope="module")
def main_module(fake_db):
    stub = types.ModuleType("backend.database.supabase")
    stub.supabase = fake_db
    saved = {k: sys.modules.get(k) for k in ("backend.database.supabase", "backend.main")}
    sys.modules["backend.database.supabase"] = stub
    for name in [m for m in sys.modules if m.startswith("backend.storage")] + ["backend.main"]:
        sys.modules.pop(name, None)
    import backend.main as main

    yield main
    for name in [m for m in sys.modules if m.startswith("backend.storage")] + ["backend.main"]:
        sys.modules.pop(name, None)
    for key, value in saved.items():
        if value is not None:
            sys.modules[key] = value
        else:
            sys.modules.pop(key, None)


@pytest.fixture
def env(main_module, fake_db, monkeypatch):
    from backend import auth

    fake_db.tables.clear()
    auth.clear_cache()
    monkeypatch.delenv("AUTH_DISABLED", raising=False)
    users = {"tok-a": auth.User(id="ua", email="a@x"), "tok-b": auth.User(id="ub", email="b@x")}

    def verify(token):
        if token not in users:
            raise auth.TokenRejected("bad")
        return users[token]

    monkeypatch.setattr(auth, "verify_token", verify)

    contexts = []

    def fake_execute(command, modality, user, context=""):
        contexts.append(context)
        if command == "boom":
            raise HTTPException(status_code=404, detail="No accepted skills found.")
        skill = types.SimpleNamespace(skill_id="s1", skill_name="Sort PDFs", environment="macos")
        return {
            "message": "Command processed.",
            "command": command,
            "text": f"Did: {command}",
            "speakable": None,
            "modality": modality,
            "reply": None,
            "resolved_skills": [skill],
            "skill_runs": [],
            "execution_result": types.SimpleNamespace(success=True),
        }

    monkeypatch.setattr(main_module, "_execute_command", fake_execute)
    scheduled = []
    monkeypatch.setattr(
        main_module.chat_memory,
        "compact_chat",
        lambda chat, messages, user_id: scheduled.append((chat["id"], len(messages), user_id)),
    )
    return types.SimpleNamespace(
        client=TestClient(main_module.app),
        contexts=contexts,
        scheduled=scheduled,
        a={"Authorization": "Bearer tok-a"},
        b={"Authorization": "Bearer tok-b"},
    )


def _new_chat(env, headers):
    response = env.client.post("/chats", headers=headers)
    assert response.status_code == 200
    return response.json()["id"]


def _send(env, chat_id, text, headers=None):
    return env.client.post(
        f"/chats/{chat_id}/message",
        json={"command": text},
        headers=headers or env.a,
    )


def test_chats_need_sign_in(env):
    assert env.client.get("/chats").status_code == 401
    assert env.client.post("/chats/x/message", json={"command": "hi"}).status_code == 401


def test_new_chat_starts_untitled_and_empty(env):
    chat_id = _new_chat(env, env.a)
    chats = env.client.get("/chats", headers=env.a).json()
    assert [c["title"] for c in chats] == ["New chat"]
    assert env.client.get(f"/chats/{chat_id}/messages", headers=env.a).json() == []


def test_message_is_saved_with_title_and_meta(env):
    chat_id = _new_chat(env, env.a)
    body = _send(env, chat_id, "sort my pdfs").json()

    assert body["chat"]["title"] == "sort my pdfs"
    assert body["user_message"]["role"] == "user"
    assistant = body["assistant_message"]
    assert assistant["content"] == "Did: sort my pdfs"
    assert assistant["meta"] == {"success": True, "skills": [{"name": "Sort PDFs", "environment": "macos"}]}
    assert assistant["resolved_skill_ids"] == ["s1"]

    stored = env.client.get(f"/chats/{chat_id}/messages", headers=env.a).json()
    assert [m["role"] for m in stored] == ["user", "assistant"]


def test_title_is_set_once(env):
    chat_id = _new_chat(env, env.a)
    _send(env, chat_id, "first request")
    body = _send(env, chat_id, "second request").json()
    assert body["chat"]["title"] == "first request"


def test_follow_up_receives_earlier_messages_as_context(env):
    chat_id = _new_chat(env, env.a)
    _send(env, chat_id, "sort my pdfs")
    _send(env, chat_id, "do the same again")
    assert env.contexts[0] == ""
    assert "sort my pdfs" in env.contexts[1] and "Did: sort my pdfs" in env.contexts[1]


def test_two_chats_stay_separate(env):
    one, two = _new_chat(env, env.a), _new_chat(env, env.a)
    _send(env, one, "alpha task")
    _send(env, two, "beta task")
    assert "alpha" not in env.contexts[1]
    assert [m["content"] for m in env.client.get(f"/chats/{one}/messages", headers=env.a).json()][0] == "alpha task"
    assert [m["content"] for m in env.client.get(f"/chats/{two}/messages", headers=env.a).json()][0] == "beta task"


def test_new_chat_starts_clean_even_with_facts(env, main_module):
    main_module.profile_store.save_facts(
        [{"id": "f1", "text": "Name is Priya"}], user_id="ua"
    )
    chat_id = _new_chat(env, env.a)
    _send(env, chat_id, "hello")
    assert "Name is Priya" in env.contexts[0]       # facts follow the user
    assert "Recent messages" not in env.contexts[0]  # but no old messages


def test_users_cannot_touch_each_others_chats(env):
    chat_id = _new_chat(env, env.a)
    _send(env, chat_id, "private")
    assert env.client.get("/chats", headers=env.b).json() == []
    assert env.client.get(f"/chats/{chat_id}/messages", headers=env.b).status_code == 404
    assert _send(env, chat_id, "hi", env.b).status_code == 404
    assert env.client.delete(f"/chats/{chat_id}", headers=env.b).status_code == 404
    assert len(env.client.get(f"/chats/{chat_id}/messages", headers=env.a).json()) == 2


def test_failed_run_saves_nothing(env):
    chat_id = _new_chat(env, env.a)
    response = _send(env, chat_id, "boom")
    assert response.status_code == 404
    assert env.client.get(f"/chats/{chat_id}/messages", headers=env.a).json() == []
    assert env.client.get("/chats", headers=env.a).json()[0]["title"] == "New chat"


def test_delete_chat_removes_its_messages(env):
    chat_id = _new_chat(env, env.a)
    _send(env, chat_id, "x")
    assert env.client.delete(f"/chats/{chat_id}", headers=env.a).status_code == 200
    assert env.client.get("/chats", headers=env.a).json() == []
    assert env.client.get(f"/chats/{chat_id}/messages", headers=env.a).status_code == 404


def test_compaction_is_scheduled_only_past_the_window(env):
    from backend.ai import chat_memory as cm

    chat_id = _new_chat(env, env.a)
    turns = (cm.WINDOW + cm.COMPACT_BATCH) // 2
    for n in range(turns - 1):
        _send(env, chat_id, f"task {n}")
    assert env.scheduled == []
    _send(env, chat_id, "the last one")
    assert env.scheduled == [(chat_id, cm.WINDOW + cm.COMPACT_BATCH, "ua")]


def test_memory_can_be_read_and_forgotten(env, main_module):
    store = main_module.profile_store
    store.save_facts(
        [{"id": "f1", "text": "Name is Priya"}, {"id": "f2", "text": "Likes PDFs"}], user_id="ua"
    )
    store.save_facts([{"id": "g1", "text": "Other user"}], user_id="ub")

    assert [f["id"] for f in env.client.get("/memory", headers=env.a).json()["facts"]] == ["f1", "f2"]
    assert env.client.delete("/memory/f1", headers=env.a).json()["facts"] == [{"id": "f2", "text": "Likes PDFs"}]
    assert env.client.delete("/memory/f1", headers=env.a).status_code == 404
    assert env.client.delete("/memory/g1", headers=env.a).status_code == 404  # not theirs

    assert env.client.delete("/memory", headers=env.a).json() == {"facts": []}
    assert env.client.get("/memory", headers=env.a).json() == {"facts": []}
    assert [f["id"] for f in env.client.get("/memory", headers=env.b).json()["facts"]] == ["g1"]
