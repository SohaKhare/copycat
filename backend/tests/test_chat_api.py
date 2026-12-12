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

    main._orig_execute_command = main._execute_command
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
    # These tests run real file operations for macOS plans. execute_plan refuses a
    # plan whose environment differs from the host, which made them pass on a Mac
    # and fail on Linux CI. The file operations themselves are not OS specific.
    monkeypatch.setattr("backend.executors.router.get_current_environment", lambda: "macos")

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
    assert assistant["meta"] == {"success": True, "skills": [{"name": "Sort PDFs", "environment": "macos"}], "runs": []}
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


# --- Phase D1: undo and resume-from-failure --------------------------------


def _plan(steps, env_name="macos"):
    from backend.models.execution import ExecutionPlan, ExecutionPlanStep

    return ExecutionPlan(
        skill_id="s1", skill_name="Sort", environment=env_name, goal="g", parameters=[],
        steps=[
            ExecutionPlanStep(step_number=i, action=a, description=a, parameters=p)
            for i, (a, p) in enumerate(steps, 1)
        ],
    )


def _record_run(main_module, plan, user_id="ua", command="sort my files"):
    """Run a plan for real and store it as history, the way the orchestrator does."""

    result = main_module.execute_plan(plan)
    return main_module.save_execution(
        command=command, skill_id="s1", skill_name="Sort", environment=plan.environment,
        success=result.success, execution_plan=plan.model_dump(),
        execution_result=result.model_dump(), user_id=user_id,
    )


def test_undo_and_resume_need_sign_in(env):
    assert env.client.post("/execution-history/x/undo").status_code == 401
    assert env.client.post("/execution-history/x/resume").status_code == 401


def test_undo_restores_files_and_is_recorded(env, main_module, workspace):
    (workspace / "x.txt").write_text("data")
    record = _record_run(main_module, _plan([
        ("create_folder", {"folder_path": "Out"}),
        ("move_file", {"source_path": "x.txt", "destination_folder": "Out"}),
    ]))
    assert (workspace / "Out/x.txt").exists()

    response = env.client.post(f"/execution-history/{record['id']}/undo", headers=env.a)
    assert response.status_code == 200
    body = response.json()
    assert body["fully_restored"] is True and len(body["undone"]) == 2
    assert (workspace / "x.txt").read_text() == "data" and not (workspace / "Out").exists()
    assert body["execution_history"]["execution_result"]["details"]["undone"]

    again = env.client.post(f"/execution-history/{record['id']}/undo", headers=env.a)
    assert again.status_code == 409


def test_undo_is_scoped_to_the_owner(env, main_module, workspace):
    (workspace / "x.txt").write_text("data")
    record = _record_run(main_module, _plan([("rename_file", {"file_path": "x.txt", "new_name": "y.txt"})]))
    assert env.client.post(f"/execution-history/{record['id']}/undo", headers=env.b).status_code == 404
    assert (workspace / "y.txt").exists()


def test_undo_with_nothing_reversible_is_rejected(env, main_module, workspace):
    (workspace / "Keep").mkdir()
    record = _record_run(main_module, _plan([("create_folder", {"folder_path": "Keep"})]))
    assert env.client.post(f"/execution-history/{record['id']}/undo", headers=env.a).status_code == 400


def test_browser_runs_cannot_be_undone_or_resumed(env, main_module):
    record = main_module.save_execution(
        command="c", skill_id="s", skill_name="n", environment="browser", success=False,
        execution_plan={}, execution_result={"details": {"failed_step": 1}}, user_id="ua",
    )
    for action in ("undo", "resume"):
        response = env.client.post(f"/execution-history/{record['id']}/{action}", headers=env.a)
        assert response.status_code == 400 and "browser" in response.json()["detail"]


def test_resume_continues_from_the_failed_step_only(env, main_module, workspace):
    record = _record_run(main_module, _plan([
        ("create_folder", {"folder_path": "Out"}),
        ("move_file", {"source_path": "late.txt", "destination_folder": "Out"}),
        ("create_folder", {"folder_path": "Out/After"}),
    ]))
    assert record["success"] is False
    assert record["execution_result"]["details"]["failed_step"] == 2

    (workspace / "late.txt").write_text("arrived")  # the thing that was missing
    (workspace / "Out" / "marker").write_text("step 1 must not be redone")

    response = env.client.post(f"/execution-history/{record['id']}/resume", headers=env.a)
    assert response.status_code == 200
    body = response.json()
    assert body["execution_result"]["success"] is True
    assert (workspace / "Out/late.txt").read_text() == "arrived"
    assert (workspace / "Out/After").is_dir()
    assert (workspace / "Out/marker").exists()  # untouched (step 1 skipped: see plan steps below)

    saved = body["execution_history"]
    assert "resumed from step 2" in saved["command"]
    assert [s["step_number"] for s in saved["execution_plan"]["steps"]] == [2, 3]

    # The original is marked as resumed and cannot be resumed again.
    original = env.client.get(f"/execution-history/{record['id']}", headers=env.a).json()
    assert original["execution_result"]["details"]["resumed_as"] == saved["id"]
    again = env.client.post(f"/execution-history/{record['id']}/resume", headers=env.a)
    assert again.status_code == 409 and "already resumed" in again.json()["detail"]


def test_resume_rejects_a_run_that_succeeded_or_was_undone(env, main_module, workspace):
    ok = _record_run(main_module, _plan([("create_folder", {"folder_path": "A"})]))
    assert env.client.post(f"/execution-history/{ok['id']}/resume", headers=env.a).status_code == 400

    failed = _record_run(main_module, _plan([
        ("create_folder", {"folder_path": "B"}),
        ("find_file", {"file_path": "nope.txt"}),
    ]))
    assert env.client.post(f"/execution-history/{failed['id']}/undo", headers=env.a).status_code == 200
    assert env.client.post(f"/execution-history/{failed['id']}/resume", headers=env.a).status_code == 409


# --- Phase D2: preview, confirm, cancel --------------------------------------


@pytest.fixture
def preview_env(env, main_module, monkeypatch):
    """Real _execute_command, with the model-backed steps replaced by stubs."""

    from backend import pending_runs
    from backend.voice.command_bridge import PreviewOutcome

    pending_runs.clear()
    monkeypatch.setattr(main_module, "_execute_command", main_module._orig_execute_command)
    monkeypatch.setattr(main_module, "get_accepted_skills", lambda user_id: [{"id": "s1"}])

    calls = types.SimpleNamespace(planned_runs=[], previews=0, changing=True)
    resolution = types.SimpleNamespace(reasoning="because", skills=[])
    skill = types.SimpleNamespace(skill_id="s1", skill_name="Sort", environment="macos")

    def finished(command):
        reply = types.SimpleNamespace(text=f"Did: {command}", speakable=None)
        return types.SimpleNamespace(
            reply=reply, resolved_skill=None, resolved_skills=[skill], reasoning="",
            skill_runs=[], execution_plan=None, execution_result=types.SimpleNamespace(success=True),
            execution_history=None, stopped_at_order=None,
        )

    def fake_preview(command, modality, user_id, context=""):
        calls.previews += 1
        if not calls.changing:
            return finished(command)
        plan = _plan([("create_folder", {"folder_path": "Out"}), ("move_file", {"source_path": "gone.txt", "destination_folder": "Out"})])
        return PreviewOutcome(resolution=resolution, planned=[types.SimpleNamespace(execution_plan=plan)], plans=[plan])

    def fake_run_planned(command, modality, user_id, resolution, planned):
        calls.planned_runs.append((command, planned))
        done = finished(command)
        done.skill_runs = [types.SimpleNamespace(environment="macos", execution_history={"id": "hist-1"})]
        return done

    monkeypatch.setattr(main_module, "preview_command", fake_preview)
    monkeypatch.setattr(main_module, "run_planned", fake_run_planned)
    env.calls = calls
    return env


def _preview(env, chat_id, text="sort it", headers=None):
    return env.client.post(
        f"/chats/{chat_id}/message", json={"command": text, "preview": True},
        headers=headers or env.a,
    )


def test_preview_returns_the_plan_and_saves_nothing(preview_env, workspace):
    env = preview_env
    chat_id = _new_chat(env, env.a)
    body = _preview(env, chat_id).json()

    assert body["needs_confirmation"] is True and body["token"]
    [plan] = body["preview"]["plans"]
    assert plan["changes_files"] is True
    assert [s["action"] for s in plan["steps"]] == ["create_folder", "move_file"]
    assert plan["warnings"] == [{"step_number": 2, "message": "gone.txt doesn't exist yet."}]

    assert env.calls.planned_runs == []  # nothing ran
    assert env.client.get(f"/chats/{chat_id}/messages", headers=env.a).json() == []
    assert not (workspace / "Out").exists()


def test_confirm_runs_exactly_the_held_plan_then_saves_the_turn(preview_env):
    env = preview_env
    chat_id = _new_chat(env, env.a)
    held = _preview(env, chat_id).json()

    response = env.client.post(f"/chats/{chat_id}/confirm", json={"token": held["token"]}, headers=env.a)
    assert response.status_code == 200
    body = response.json()
    assert body["text"] == "Did: sort it"
    assert body["user_message"]["content"] == "sort it"
    assert body["assistant_message"]["role"] == "assistant"
    assert body["assistant_message"]["meta"]["runs"] == [{"id": "hist-1", "environment": "macos"}]
    [(command, planned)] = env.calls.planned_runs
    assert command == "sort it" and planned[0].execution_plan.steps[0].action == "create_folder"

    messages = env.client.get(f"/chats/{chat_id}/messages", headers=env.a).json()
    assert [m["role"] for m in messages] == ["user", "assistant"]


def test_a_preview_can_only_be_confirmed_once(preview_env):
    env = preview_env
    chat_id = _new_chat(env, env.a)
    token = _preview(env, chat_id).json()["token"]
    assert env.client.post(f"/chats/{chat_id}/confirm", json={"token": token}, headers=env.a).status_code == 200
    again = env.client.post(f"/chats/{chat_id}/confirm", json={"token": token}, headers=env.a)
    assert again.status_code == 404 and "expired or was already used" in again.json()["detail"]
    assert len(env.calls.planned_runs) == 1


def test_someone_else_cannot_confirm_my_preview(preview_env):
    env = preview_env
    chat_id = _new_chat(env, env.a)
    token = _preview(env, chat_id).json()["token"]
    assert env.client.post(f"/chats/{chat_id}/confirm", json={"token": token}, headers=env.b).status_code == 404
    assert env.calls.planned_runs == []
    # ...and it is still mine to confirm
    assert env.client.post(f"/chats/{chat_id}/confirm", json={"token": token}, headers=env.a).status_code == 200


def test_a_preview_cannot_be_confirmed_in_another_chat(preview_env):
    env = preview_env
    first, second = _new_chat(env, env.a), _new_chat(env, env.a)
    token = _preview(env, first).json()["token"]
    assert env.client.post(f"/chats/{second}/confirm", json={"token": token}, headers=env.a).status_code == 404


def test_cancel_discards_the_preview(preview_env):
    env = preview_env
    chat_id = _new_chat(env, env.a)
    token = _preview(env, chat_id).json()["token"]
    assert env.client.delete(f"/chats/{chat_id}/pending/{token}", headers=env.a).status_code == 200
    assert env.client.post(f"/chats/{chat_id}/confirm", json={"token": token}, headers=env.a).status_code == 404
    assert env.calls.planned_runs == []
    assert env.client.get(f"/chats/{chat_id}/messages", headers=env.a).json() == []


def test_plans_that_change_nothing_run_straight_away(preview_env):
    env = preview_env
    env.calls.changing = False
    chat_id = _new_chat(env, env.a)
    body = _preview(env, chat_id, "what is in Downloads").json()
    assert "needs_confirmation" not in body
    assert body["user_message"]["content"] == "what is in Downloads"
    assert len(env.client.get(f"/chats/{chat_id}/messages", headers=env.a).json()) == 2


def test_confirm_and_cancel_need_sign_in(env):
    assert env.client.post("/chats/x/confirm", json={"token": "t"}).status_code == 401
    assert env.client.delete("/chats/x/pending/t").status_code == 401
