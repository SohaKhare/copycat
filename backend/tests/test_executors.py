"""File executors must never touch anything outside the workspace."""

import os

import pytest

from backend.executors import macos, windows
from backend.models.execution import ExecutionPlan, ExecutionPlanStep

EXECUTORS = [macos, windows]


@pytest.fixture(params=EXECUTORS, ids=lambda m: m.__name__.rsplit(".", 1)[-1])
def ex(request):
    return request.param


# --- get_safe_path -------------------------------------------------------


def test_safe_path_inside_workspace(ex, workspace):
    assert ex.get_safe_path("Docs/a.txt") == workspace / "Docs" / "a.txt"


def test_safe_path_workspace_itself(ex, workspace):
    assert ex.get_safe_path(".") == workspace


@pytest.mark.parametrize("bad", ["../escape", "a/../../escape", "/etc/passwd"])
def test_safe_path_rejects_escape(ex, workspace, bad):
    with pytest.raises(ValueError, match="outside"):
        ex.get_safe_path(bad)


def test_safe_path_rejects_symlink_escape(ex, workspace, tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    os.symlink(outside, workspace / "link")
    with pytest.raises(ValueError, match="outside"):
        ex.get_safe_path("link/secret.txt")


def test_safe_path_follows_changed_workspace(ex, workspace, tmp_path, monkeypatch):
    other = (tmp_path / "other").resolve()
    other.mkdir()
    monkeypatch.setenv("COPYCAT_WORKSPACE", str(other))
    assert ex.get_safe_path("x") == other / "x"


# --- operations ----------------------------------------------------------


def test_create_folder(ex, workspace):
    assert ex.create_folder({"folder_path": "New/Sub"})["created"] is True
    assert (workspace / "New" / "Sub").is_dir()
    assert ex.create_folder({"folder_path": "New/Sub"})["created"] is False


def test_create_folder_outside_rejected(ex, workspace, tmp_path):
    with pytest.raises(ValueError):
        ex.create_folder({"folder_path": "../evil"})
    assert not (tmp_path / "evil").exists()


def test_find_and_verify(ex, workspace):
    (workspace / "f.txt").write_text("hi")
    assert ex.find_file({"file_path": "f.txt"})["found"] is True
    assert ex.verify_exists({"path": "f.txt"})["exists"] is True
    with pytest.raises(FileNotFoundError):
        ex.find_file({"file_path": "missing.txt"})
    with pytest.raises(ValueError):
        ex.find_folder({"folder_path": "f.txt"})


def test_move_file(ex, workspace):
    (workspace / "a.txt").write_text("hi")
    (workspace / "Dest").mkdir()
    ex.move_file({"source_path": "a.txt", "destination_folder": "Dest"})
    assert not (workspace / "a.txt").exists()
    assert (workspace / "Dest" / "a.txt").read_text() == "hi"


def test_move_file_refuses_overwrite(ex, workspace):
    (workspace / "a.txt").write_text("new")
    (workspace / "Dest").mkdir()
    (workspace / "Dest" / "a.txt").write_text("old")
    with pytest.raises(FileExistsError):
        ex.move_file({"source_path": "a.txt", "destination_folder": "Dest"})
    assert (workspace / "Dest" / "a.txt").read_text() == "old"


def test_move_file_outside_destination_rejected(ex, workspace, tmp_path):
    (workspace / "a.txt").write_text("hi")
    with pytest.raises(ValueError):
        ex.move_file({"source_path": "a.txt", "destination_folder": "../"})
    assert (workspace / "a.txt").exists()


def test_rename_folder(ex, workspace):
    (workspace / "Old").mkdir()
    ex.rename_folder({"folder_path": "Old", "new_name": "New"})
    assert (workspace / "New").is_dir() and not (workspace / "Old").exists()


def test_rename_folder_cannot_escape_via_name(ex, workspace, tmp_path):
    (workspace / "Old").mkdir()
    with pytest.raises(ValueError):
        ex.rename_folder({"folder_path": "Old", "new_name": "../../escaped"})
    assert (workspace / "Old").is_dir()


def test_missing_required_parameter(ex, workspace):
    with pytest.raises(ValueError, match="required"):
        ex.create_folder({})


def test_unknown_action_rejected(ex, workspace):
    with pytest.raises(ValueError, match="Unsupported"):
        ex.execute_step("rm_rf", {})


# --- whole plans ---------------------------------------------------------


def _plan(env, steps):
    return ExecutionPlan(
        skill_id="s1",
        skill_name="test",
        environment=env,
        goal="g",
        parameters=[],
        steps=[
            ExecutionPlanStep(step_number=i, action=a, description="", parameters=p)
            for i, (a, p) in enumerate(steps, 1)
        ],
    )


@pytest.mark.parametrize(
    "module,runner,env",
    [(macos, "execute_macos_plan", "macos"), (windows, "execute_windows_plan", "windows")],
)
def test_plan_success_reports_workspace(module, runner, env, workspace):
    plan = _plan(env, [("create_folder", {"folder_path": "P"}), ("verify_exists", {"path": "P"})])
    result = getattr(module, runner)(plan)
    assert result.success is True
    assert result.details["workspace"] == str(workspace)


@pytest.mark.parametrize(
    "module,runner,env",
    [(macos, "execute_macos_plan", "macos"), (windows, "execute_windows_plan", "windows")],
)
def test_plan_stops_at_first_failure(module, runner, env, workspace):
    plan = _plan(
        env,
        [
            ("create_folder", {"folder_path": "../evil"}),
            ("create_folder", {"folder_path": "ShouldNotExist"}),
        ],
    )
    result = getattr(module, runner)(plan)
    assert result.success is False
    assert not (workspace / "ShouldNotExist").exists()
