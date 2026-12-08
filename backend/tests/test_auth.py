import importlib
import sys
import types

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from backend import auth


class AuthApiError(Exception):
    """Stands in for supabase's AuthApiError (matched by class-name prefix)."""


def _app() -> FastAPI:
    app = FastAPI(dependencies=[Depends(auth.current_user)])

    @app.get("/health")
    def health():
        return {"ok": True}

    @app.get("/me")
    def me(user: auth.User = Depends(auth.current_user)):
        return {"id": user.id, "email": user.email}

    return app


@pytest.fixture(autouse=True)
def clean_auth(monkeypatch):
    monkeypatch.delenv("AUTH_DISABLED", raising=False)
    auth.clear_cache()
    yield
    auth.clear_cache()


@pytest.fixture
def client():
    return TestClient(_app())


def _fake_supabase(monkeypatch, *, users=None, error=None):
    """Replace backend.database.supabase with a fake whose auth.get_user we control."""

    calls = []

    def get_user(token):
        calls.append(token)
        if error is not None:
            raise error
        user = (users or {}).get(token)
        if user is None:
            raise AuthApiError("invalid JWT")
        return types.SimpleNamespace(user=types.SimpleNamespace(**user))

    module = types.ModuleType("backend.database.supabase")
    module.supabase = types.SimpleNamespace(auth=types.SimpleNamespace(get_user=get_user))
    monkeypatch.setitem(sys.modules, "backend.database.supabase", module)
    return calls


def test_public_paths_need_no_token(client):
    assert client.get("/health").status_code == 200


def test_missing_token_is_401(client):
    response = client.get("/me")
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_non_bearer_scheme_is_401(client):
    assert client.get("/me", headers={"Authorization": "Basic abc"}).status_code == 401


def test_valid_token_identifies_user(client, monkeypatch):
    _fake_supabase(monkeypatch, users={"good": {"id": "u1", "email": "a@b.co"}})
    response = client.get("/me", headers={"Authorization": "Bearer good"})
    assert response.status_code == 200
    assert response.json() == {"id": "u1", "email": "a@b.co"}


def test_bad_token_is_401(client, monkeypatch):
    _fake_supabase(monkeypatch, users={})
    response = client.get("/me", headers={"Authorization": "Bearer nope"})
    assert response.status_code == 401
    assert "sign in" in response.json()["detail"].lower()


def test_supabase_outage_is_503_not_401(client, monkeypatch):
    _fake_supabase(monkeypatch, error=ConnectionError("down"))
    response = client.get("/me", headers={"Authorization": "Bearer any"})
    assert response.status_code == 503


def test_verified_tokens_are_cached(client, monkeypatch):
    calls = _fake_supabase(monkeypatch, users={"good": {"id": "u1", "email": None}})
    for _ in range(3):
        assert client.get("/me", headers={"Authorization": "Bearer good"}).status_code == 200
    assert calls == ["good"]


def test_rejected_tokens_are_not_cached(client, monkeypatch):
    calls = _fake_supabase(monkeypatch, users={})
    for _ in range(2):
        client.get("/me", headers={"Authorization": "Bearer nope"})
    assert calls == ["nope", "nope"]


def test_cache_entries_expire(client, monkeypatch):
    calls = _fake_supabase(monkeypatch, users={"good": {"id": "u1", "email": None}})
    now = [1000.0]
    monkeypatch.setattr(auth.time, "monotonic", lambda: now[0])
    client.get("/me", headers={"Authorization": "Bearer good"})
    now[0] += auth._CACHE_TTL_SECONDS + 1
    client.get("/me", headers={"Authorization": "Bearer good"})
    assert calls == ["good", "good"]


def test_auth_disabled_allows_anonymous(client, monkeypatch):
    monkeypatch.setenv("AUTH_DISABLED", "true")
    response = client.get("/me")
    assert response.status_code == 200
    assert response.json() == {"id": None, "email": None}


def test_user_without_id_is_rejected(client, monkeypatch):
    _fake_supabase(monkeypatch, users={"odd": {"id": "", "email": None}})
    assert client.get("/me", headers={"Authorization": "Bearer odd"}).status_code == 401


# --- per-user scoping in storage ------------------------------------------------


class _Query:
    """Records the chain of calls a storage function makes."""

    def __init__(self, log):
        self.log = log
        self.rows = [{"id": "s1"}]

    def __getattr__(self, name):
        def call(*args, **kwargs):
            self.log.append((name, args))
            return self

        return call

    def execute(self):
        return types.SimpleNamespace(data=self.rows)


@pytest.fixture
def storage(monkeypatch):
    log = []
    module = types.ModuleType("backend.database.supabase")
    module.supabase = types.SimpleNamespace(table=lambda name: _Query(log))
    monkeypatch.setitem(sys.modules, "backend.database.supabase", module)
    for name in ("backend.storage.skills", "backend.storage.execution_history"):
        sys.modules.pop(name, None)
    skills = importlib.import_module("backend.storage.skills")
    history = importlib.import_module("backend.storage.execution_history")
    yield types.SimpleNamespace(skills=skills, history=history, log=log)
    for name in ("backend.storage.skills", "backend.storage.execution_history"):
        sys.modules.pop(name, None)


def test_reads_are_filtered_by_user(storage):
    storage.skills.get_skills(user_id="u1")
    assert ("eq", ("user_id", "u1")) in storage.log


def test_get_skill_filters_user_and_id(storage):
    storage.skills.get_skill("s1", user_id="u1")
    assert ("eq", ("user_id", "u1")) in storage.log
    assert ("eq", ("id", "s1")) in storage.log


def test_update_and_delete_are_filtered_by_user(storage):
    storage.skills.update_skill("s1", {"tested": True}, user_id="u1")
    storage.skills.delete_skill("s1", user_id="u1")
    assert storage.log.count(("eq", ("user_id", "u1"))) == 2


def test_history_reads_are_filtered_by_user(storage):
    storage.history.get_execution_history(user_id="u1")
    storage.history.get_execution("e1", user_id="u1")
    assert storage.log.count(("eq", ("user_id", "u1"))) == 2


def test_no_user_means_no_filter(storage):
    storage.skills.get_skills(user_id=None)
    assert not any(args[:1] == ("user_id",) for _, args in storage.log)


def test_user_id_is_required(storage):
    with pytest.raises(TypeError):
        storage.skills.get_skills()
    with pytest.raises(TypeError):
        storage.history.get_execution_history()


def test_inserts_stamp_the_owner(monkeypatch):
    inserted = []

    class Q(_Query):
        def insert(self, data):
            inserted.append(data)
            return self

    module = types.ModuleType("backend.database.supabase")
    module.supabase = types.SimpleNamespace(table=lambda name: Q([]))
    monkeypatch.setitem(sys.modules, "backend.database.supabase", module)
    sys.modules.pop("backend.storage.skills", None)
    sys.modules.pop("backend.storage.execution_history", None)
    skills = importlib.import_module("backend.storage.skills")
    history = importlib.import_module("backend.storage.execution_history")
    from backend.models.skill import Skill

    skill = Skill(name="n", description="d", steps=[], environment="browser", confidence="high")
    skills.create_skill(skill, user_id="u1")
    skills.create_skill(skill, user_id=None)
    history.save_execution("c", "s", "n", "browser", True, {}, {}, user_id="u1")
    assert inserted[0]["user_id"] == "u1"
    assert "user_id" not in inserted[1]
    assert inserted[2]["user_id"] == "u1"
    sys.modules.pop("backend.storage.skills", None)
    sys.modules.pop("backend.storage.execution_history", None)
