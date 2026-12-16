"""Phase D1: richer file verbs, per-step verification, undo and resume."""

import zipfile

import pytest

from backend.executors import fileops, macos, windows
from backend.models.execution import ExecutionPlan, ExecutionPlanStep

RUNNERS = [(macos, "execute_macos_plan", "macos"), (windows, "execute_windows_plan", "windows")]


@pytest.fixture(params=RUNNERS, ids=lambda r: r[2])
def run(request, workspace):
    module, runner, env = request.param

    def _run(steps):
        plan = ExecutionPlan(
            skill_id="s", skill_name="t", environment=env, goal="g", parameters=[],
            steps=[
                ExecutionPlanStep(step_number=i, action=a, description=a, parameters=p)
                for i, (a, p) in enumerate(steps, 1)
            ],
        )
        return getattr(module, runner)(plan)

    return _run


def _file(workspace, rel, text="hello"):
    path = workspace / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


# --- verbs -----------------------------------------------------------------


def test_copy_file_keeps_original(run, workspace):
    _file(workspace, "a/x.txt")
    (workspace / "b").mkdir()
    result = run([("copy_file", {"source_path": "a/x.txt", "destination_folder": "b"})])
    assert result.success
    assert (workspace / "a/x.txt").exists() and (workspace / "b/x.txt").read_text() == "hello"


def test_copy_file_never_overwrites(run, workspace):
    _file(workspace, "a/x.txt")
    _file(workspace, "b/x.txt", "other")
    result = run([("copy_file", {"source_path": "a/x.txt", "destination_folder": "b"})])
    assert not result.success
    assert (workspace / "b/x.txt").read_text() == "other"


def test_rename_file(run, workspace):
    _file(workspace, "x.txt")
    assert run([("rename_file", {"file_path": "x.txt", "new_name": "y.txt"})]).success
    assert (workspace / "y.txt").exists() and not (workspace / "x.txt").exists()


@pytest.mark.parametrize("bad", ["../y.txt", "a/y.txt", "..", "a\\y.txt"])
def test_rename_file_cannot_leave_its_folder(run, workspace, bad):
    _file(workspace, "x.txt")
    assert not run([("rename_file", {"file_path": "x.txt", "new_name": bad})]).success
    assert (workspace / "x.txt").exists()


def test_delete_to_trash_is_recoverable_not_permanent(run, workspace):
    _file(workspace, "x.txt", "precious")
    result = run([("delete_to_trash", {"path": "x.txt"})])
    assert result.success and not (workspace / "x.txt").exists()
    trashed = list((workspace / fileops.TRASH_DIR).rglob("x.txt"))
    assert len(trashed) == 1 and trashed[0].read_text() == "precious"


def test_cannot_trash_the_workspace_or_the_trash(run, workspace):
    assert not run([("delete_to_trash", {"path": "."})]).success
    _file(workspace, "x.txt")
    run([("delete_to_trash", {"path": "x.txt"})])
    assert not run([("delete_to_trash", {"path": fileops.TRASH_DIR})]).success
    assert workspace.exists()


def test_delete_outside_workspace_rejected(run, workspace):
    assert not run([("delete_to_trash", {"path": "../anything"})]).success


def test_zip_folder_makes_a_valid_archive(run, workspace):
    _file(workspace, "Docs/a.txt", "A")
    _file(workspace, "Docs/sub/b.txt", "B")
    assert run([("zip_folder", {"folder_path": "Docs"})]).success
    with zipfile.ZipFile(workspace / "Docs.zip") as z:
        assert {"a.txt", "sub/b.txt"} <= set(z.namelist())
        assert not any(n.endswith(".zip") for n in z.namelist())  # never zips itself
    assert not list(workspace.glob(".*.zip"))  # no temp file left behind


def test_zip_folder_refuses_existing_archive(run, workspace):
    _file(workspace, "Docs/a.txt")
    _file(workspace, "Docs.zip", "keep me")
    assert not run([("zip_folder", {"folder_path": "Docs"})]).success
    assert (workspace / "Docs.zip").read_text() == "keep me"


# --- verification ----------------------------------------------------------


def test_steps_are_reported_as_verified(run, workspace):
    _file(workspace, "x.txt")
    (workspace / "D").mkdir()
    result = run([
        ("move_file", {"source_path": "x.txt", "destination_folder": "D"}),
        ("verify_exists", {"path": "D/x.txt"}),
    ])
    first, second = result.details["steps"]
    assert first["verified"] is True and second["verified"] is False  # read-only verb


def test_verification_failure_fails_the_step(workspace, monkeypatch):
    _file(workspace, "x.txt")
    (workspace / "D").mkdir()
    # A move that "succeeds" without actually moving must not be trusted.
    monkeypatch.setattr(macos.shutil, "move", lambda *a, **k: None)
    plan = ExecutionPlan(
        skill_id="s", skill_name="t", environment="macos", goal="g", parameters=[],
        steps=[ExecutionPlanStep(step_number=1, action="move_file", description="",
                                 parameters={"source_path": "x.txt", "destination_folder": "D"})],
    )
    result = macos.execute_macos_plan(plan)
    assert result.success is False
    assert result.details["failed_step"] == 1
    assert "to exist" in result.details["steps"][0]["error"]


# --- undo ------------------------------------------------------------------


def test_undo_reverses_a_whole_run(run, workspace):
    _file(workspace, "x.txt", "data")
    result = run([
        ("create_folder", {"folder_path": "Sorted"}),
        ("copy_file", {"source_path": "x.txt", "destination_folder": "Sorted"}),
        ("rename_file", {"file_path": "x.txt", "new_name": "z.txt"}),
        ("zip_folder", {"folder_path": "Sorted"}),
        ("delete_to_trash", {"path": "z.txt"}),
    ])
    assert result.success and result.details["undoable"] is True

    outcomes = fileops.undo_steps(result.details["steps"])
    assert all(o["ok"] for o in outcomes), outcomes
    assert (workspace / "x.txt").read_text() == "data"
    assert not (workspace / "Sorted").exists()
    assert not (workspace / "Sorted.zip").exists()
    assert not (workspace / "z.txt").exists()


def test_undo_of_existing_folder_does_not_remove_it(run, workspace):
    (workspace / "Keep").mkdir()
    result = run([("create_folder", {"folder_path": "Keep"})])
    assert result.details["steps"][0]["undo"] is None
    assert fileops.undo_steps(result.details["steps"]) == []
    assert (workspace / "Keep").is_dir()


def test_undo_skips_what_changed_instead_of_clobbering(run, workspace):
    _file(workspace, "x.txt", "mine")
    (workspace / "D").mkdir()
    result = run([("move_file", {"source_path": "x.txt", "destination_folder": "D"})])
    _file(workspace, "x.txt", "someone made a new one")  # the original path is taken again
    [outcome] = fileops.undo_steps(result.details["steps"])
    assert outcome["ok"] is False and "already exists" in outcome["reason"]
    assert (workspace / "x.txt").read_text() == "someone made a new one"
    assert (workspace / "D/x.txt").read_text() == "mine"


def test_undo_keeps_a_folder_that_is_no_longer_empty(run, workspace):
    result = run([("create_folder", {"folder_path": "New"})])
    _file(workspace, "New/user-file.txt")
    [outcome] = fileops.undo_steps(result.details["steps"])
    assert outcome["ok"] is False and (workspace / "New/user-file.txt").exists()


@pytest.mark.parametrize(
    "entry",
    [
        {"op": "remove_file", "path": "/etc/hosts"},
        {"op": "rmdir", "path": "/tmp"},
        {"op": "move", "from": "/etc/hosts", "to": "WS/stolen"},
    ],
)
def test_tampered_undo_cannot_touch_files_outside_workspace(workspace, entry):
    entry = {k: (str(workspace / "stolen") if v == "WS/stolen" else v) for k, v in entry.items()}
    outcome = fileops.apply_undo(entry)
    assert outcome["ok"] is False and "outside" in outcome["reason"]


def test_unknown_undo_op_is_reported_not_raised(workspace):
    assert fileops.apply_undo({"op": "rm -rf"})["ok"] is False


# --- failure reporting -----------------------------------------------------


def test_failed_run_names_the_failed_step_and_stays_undoable(run, workspace):
    _file(workspace, "x.txt")
    result = run([
        ("create_folder", {"folder_path": "Out"}),
        ("move_file", {"source_path": "missing.txt", "destination_folder": "Out"}),
        ("create_folder", {"folder_path": "NeverRuns"}),
    ])
    assert result.success is False
    assert result.details["failed_step"] == 2
    assert [s["success"] for s in result.details["steps"]] == [True, False]
    assert result.details["undoable"] is True
    assert not (workspace / "NeverRuns").exists()
    assert "File not found: missing.txt" in result.message


def test_undo_removes_parent_folders_the_run_created(run, workspace):
    result = run([("create_folder", {"folder_path": "Study/Year1/OS"})])
    assert (workspace / "Study/Year1/OS").is_dir()
    assert all(o["ok"] for o in fileops.undo_steps(result.details["steps"]))
    assert not (workspace / "Study").exists()


def test_undo_keeps_a_parent_that_already_existed(run, workspace):
    (workspace / "Study").mkdir()
    result = run([("create_folder", {"folder_path": "Study/OS"})])
    assert all(o["ok"] for o in fileops.undo_steps(result.details["steps"]))
    assert (workspace / "Study").is_dir() and not (workspace / "Study/OS").exists()


def test_undo_stops_at_a_parent_that_gained_user_files(run, workspace):
    result = run([("create_folder", {"folder_path": "Study/OS"})])
    (workspace / "Study" / "mine.txt").write_text("keep")
    [outcome] = fileops.undo_steps(result.details["steps"])
    assert outcome["ok"] is False and "not empty" in outcome["reason"]
    assert (workspace / "Study/mine.txt").exists() and not (workspace / "Study/OS").exists()


def test_undoing_a_trash_step_leaves_no_empty_trash_slot(run, workspace):
    (workspace / "x.txt").write_text("x")
    result = run([("delete_to_trash", {"path": "x.txt"})])
    fileops.undo_steps(result.details["steps"])
    assert (workspace / "x.txt").read_text() == "x"
    assert not any((workspace / fileops.TRASH_DIR).iterdir())


# --- move_matching_files ---------------------------------------------------


def _bulk(pattern, source="Downloads", dest="Study/OS"):
    return [
        ("create_folder", {"folder_path": dest}),
        ("move_matching_files", {"source_folder": source, "pattern": pattern, "destination_folder": dest}),
    ]


def test_move_matching_files_moves_only_matches_and_ignores_case(run, workspace):
    _file(workspace, "Downloads/os-notes.pdf")
    _file(workspace, "Downloads/OS-lecture.PDF")
    _file(workspace, "Downloads/networks.pdf")
    _file(workspace, "Downloads/os-notes.txt")

    result = run(_bulk("os*.pdf"))

    assert result.success
    assert sorted(p.name for p in (workspace / "Study/OS").iterdir()) == ["OS-lecture.PDF", "os-notes.pdf"]
    assert (workspace / "Downloads/networks.pdf").exists()
    assert (workspace / "Downloads/os-notes.txt").exists()
    step = result.details["steps"][-1]
    assert step["verified"] is True and step["result"]["count"] == 2


def test_move_matching_files_does_not_recurse_or_touch_hidden_files(run, workspace):
    _file(workspace, "Downloads/a.pdf")
    _file(workspace, "Downloads/Nested/b.pdf")
    _file(workspace, "Downloads/.hidden.pdf")

    assert run(_bulk("*.pdf")).success

    assert (workspace / "Study/OS/a.pdf").exists()
    assert (workspace / "Downloads/Nested/b.pdf").exists()
    assert (workspace / "Downloads/.hidden.pdf").exists()


def test_move_matching_files_never_overwrites(run, workspace):
    _file(workspace, "Downloads/a.pdf", "new")
    _file(workspace, "Study/OS/a.pdf", "old")
    _file(workspace, "Downloads/b.pdf")

    result = run([("move_matching_files", {
        "source_folder": "Downloads", "pattern": "*.pdf", "destination_folder": "Study/OS"})])

    assert result.success
    assert (workspace / "Study/OS/a.pdf").read_text() == "old"
    assert (workspace / "Downloads/a.pdf").read_text() == "new"
    assert (workspace / "Study/OS/b.pdf").exists()
    skipped = result.details["steps"][0]["result"]["skipped"]
    assert [s["name"] for s in skipped] == ["a.pdf"]


def test_move_matching_files_with_no_match_succeeds_and_changes_nothing(run, workspace):
    _file(workspace, "Downloads/a.txt")

    result = run(_bulk("*.pdf"))

    assert result.success
    assert result.details["steps"][-1]["result"]["count"] == 0
    assert result.details["steps"][-1].get("undo") is None


@pytest.mark.parametrize("pattern", ["../*.pdf", "sub/*.pdf", "..", "a\\*.pdf", ""])
def test_move_matching_files_rejects_patterns_with_folders(run, workspace, pattern):
    _file(workspace, "Downloads/a.pdf")
    (workspace / "Study").mkdir()

    result = run([("move_matching_files", {
        "source_folder": "Downloads", "pattern": pattern, "destination_folder": "Study"})])

    assert not result.success
    assert (workspace / "Downloads/a.pdf").exists()


def test_move_matching_files_stays_inside_the_workspace(run, workspace, tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "x.pdf").write_text("x")
    (workspace / "Study").mkdir()

    result = run([("move_matching_files", {
        "source_folder": str(outside), "pattern": "*.pdf", "destination_folder": "Study"})])

    assert not result.success
    assert (outside / "x.pdf").exists()


def test_move_matching_files_refuses_a_huge_match_without_moving_anything(run, workspace, monkeypatch):
    monkeypatch.setattr(fileops, "MAX_MATCHES", 2)
    for name in ("a", "b", "c"):
        _file(workspace, f"Downloads/{name}.pdf")

    result = run(_bulk("*.pdf"))

    assert not result.success
    assert len(list((workspace / "Downloads").iterdir())) == 3


def test_move_matching_files_is_undoable(run, workspace):
    _file(workspace, "Downloads/a.pdf", "A")
    _file(workspace, "Downloads/b.pdf", "B")
    result = run(_bulk("*.pdf"))
    steps = result.details["steps"]

    outcomes = fileops.undo_steps(steps)

    assert all(o["ok"] for o in outcomes), outcomes
    assert (workspace / "Downloads/a.pdf").read_text() == "A"
    assert (workspace / "Downloads/b.pdf").read_text() == "B"
    # The run also made Study/OS, so undoing the run takes that folder away again.
    assert not (workspace / "Study/OS").exists()


def test_undo_of_a_bulk_move_reports_what_it_could_not_restore(run, workspace):
    _file(workspace, "Downloads/a.pdf")
    _file(workspace, "Downloads/b.pdf")
    steps = run(_bulk("*.pdf")).details["steps"]
    (workspace / "Study/OS/a.pdf").unlink()

    outcome = fileops.apply_undo(steps[-1]["undo"])

    assert outcome["ok"] is False
    assert "Restored 1" in outcome["reason"]
    assert (workspace / "Downloads/b.pdf").exists()


def test_undo_of_a_bulk_move_refuses_paths_outside_the_workspace(workspace, tmp_path):
    entry = {"op": "move_many", "moves": [{"from": str(tmp_path / "x"), "to": str(workspace / "y")}]}

    assert fileops.apply_undo(entry)["ok"] is False
