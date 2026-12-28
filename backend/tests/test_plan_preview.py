"""Phase D2: describing a plan before it runs, and the preflight warnings."""

import pytest

from backend.ai import plan_preview as pp
from backend.models.execution import ExecutionPlan, ExecutionPlanStep


def plan(steps, env="macos"):
    return ExecutionPlan(
        skill_id="s", skill_name="Sort", environment=env, goal="g", parameters=[],
        steps=[
            ExecutionPlanStep(step_number=i, action=a, description=f"do {a}", parameters=p)
            for i, (a, p) in enumerate(steps, 1)
        ],
    )


@pytest.mark.parametrize(
    "action,params",
    [
        ("create_folder", {"folder_path": "A"}),
        ("move_file", {"source_path": "a", "destination_folder": "b"}),
        ("copy_file", {"source_path": "a", "destination_folder": "b"}),
        ("rename_file", {"file_path": "a", "new_name": "b"}),
        ("rename_folder", {"folder_path": "a", "new_name": "b"}),
        ("zip_folder", {"folder_path": "a"}),
        ("delete_to_trash", {"path": "a"}),
    ],
)
def test_every_changing_verb_needs_confirmation(action, params):
    assert pp.needs_confirmation([plan([(action, params)])])


def test_read_only_plan_does_not_need_confirmation():
    p = plan([("find_folder", {"folder_path": "A"}), ("verify_exists", {"path": "A"})])
    assert not pp.needs_confirmation([p])


def test_browser_plans_never_need_confirmation():
    assert not pp.needs_confirmation([plan([("create_folder", {"folder_path": "A"})], env="browser")])


def test_one_changing_plan_among_many_is_enough():
    read = plan([("find_file", {"file_path": "a"})])
    write = plan([("create_folder", {"folder_path": "A"})])
    assert pp.needs_confirmation([read, write])


# --- preflight ---------------------------------------------------------------


def test_preflight_is_clean_when_everything_exists(workspace):
    (workspace / "a.txt").write_text("x")
    (workspace / "D").mkdir()
    p = plan([("move_file", {"source_path": "a.txt", "destination_folder": "D"})])
    assert pp.preflight(p) == []


def test_preflight_warns_about_a_missing_source(workspace):
    (workspace / "D").mkdir()
    issues = pp.preflight(plan([("move_file", {"source_path": "nope.txt", "destination_folder": "D"})]))
    assert issues == [{"step_number": 1, "message": "nope.txt doesn't exist yet."}]


def test_preflight_allows_a_folder_an_earlier_step_creates(workspace):
    (workspace / "a.txt").write_text("x")
    p = plan([
        ("create_folder", {"folder_path": "Sorted/PDFs"}),
        ("move_file", {"source_path": "a.txt", "destination_folder": "Sorted/PDFs"}),
        ("zip_folder", {"folder_path": "Sorted"}),
    ])
    assert pp.preflight(p) == []


def test_preflight_follows_a_rename_then_use(workspace):
    (workspace / "a.txt").write_text("x")
    (workspace / "D").mkdir()
    p = plan([
        ("rename_file", {"file_path": "a.txt", "new_name": "b.txt"}),
        ("move_file", {"source_path": "b.txt", "destination_folder": "D"}),
    ])
    assert pp.preflight(p) == []


def test_preflight_flags_paths_outside_the_workspace(workspace):
    [issue] = pp.preflight(plan([("delete_to_trash", {"path": "../secrets"})]))
    assert "outside your workspace" in issue["message"]


def test_preflight_flags_a_missing_parameter(workspace):
    (workspace / "D").mkdir()
    [issue] = pp.preflight(plan([("move_file", {"destination_folder": "D"})]))
    assert "source_path is missing" in issue["message"]


def test_preflight_never_touches_the_disk(workspace):
    (workspace / "a.txt").write_text("x")
    before = sorted(p.name for p in workspace.rglob("*"))
    pp.preflight(plan([
        ("create_folder", {"folder_path": "New"}),
        ("delete_to_trash", {"path": "a.txt"}),
        ("zip_folder", {"folder_path": "New"}),
    ]))
    assert sorted(p.name for p in workspace.rglob("*")) == before


def test_preflight_skips_browser_plans(workspace):
    assert pp.preflight(plan([("click", {"path": "missing"})], env="browser")) == []


def test_describe_flags_deletes_and_changes(workspace):
    (workspace / "a.txt").write_text("x")
    d = pp.describe(plan([("find_file", {"file_path": "a.txt"}), ("delete_to_trash", {"path": "a.txt"})]))
    assert d["changes_files"] and d["includes_delete"]
    assert [s["changes"] for s in d["steps"]] == [False, True]
    assert d["warnings"] == []


def test_a_parent_of_a_created_folder_counts_as_existing(workspace):
    p = plan([
        ("create_folder", {"folder_path": "Sorted/PDFs"}),
        ("zip_folder", {"folder_path": "Sorted"}),
    ])
    assert pp.preflight(p) == []


def test_a_sibling_of_a_created_folder_is_still_flagged(workspace):
    p = plan([
        ("create_folder", {"folder_path": "Sorted/PDFs"}),
        ("zip_folder", {"folder_path": "Other"}),
    ])
    assert [i["message"] for i in pp.preflight(p)] == ["Other doesn't exist yet."]


def test_preview_warns_when_a_pattern_matches_nothing(workspace):
    from backend.ai import plan_preview
    from backend.models.execution import ExecutionPlan, ExecutionPlanStep

    (workspace / "Downloads").mkdir()
    (workspace / "Downloads" / "notes.txt").write_text("x")
    (workspace / "Study").mkdir()
    plan = ExecutionPlan(
        skill_id="s", skill_name="t", environment="macos", goal="g", parameters=[],
        steps=[ExecutionPlanStep(step_number=1, action="move_matching_files", description="d", parameters={
            "source_folder": "Downloads", "pattern": "*.pdf", "destination_folder": "Study"})],
    )

    described = plan_preview.describe(plan)

    assert described["changes_files"] is True
    assert described["steps"][0]["changes"] is True
    assert any("match" in w["message"] for w in described["warnings"])


# --- browser runs: pause only when they cross sites or may change something ---

from backend.ai import plan_preview as _pp
from backend.models.execution import ExecutionPlan as _Plan, ExecutionPlanStep as _Step


def _browser_plan(name, steps, request):
    return _Plan(
        skill_id="s", skill_name=name, environment="browser",
        goal=f'Learned skill: {name}\nCurrent user request: "{request}"\nUse the browser tools.',
        parameters=[],
        steps=[_Step(step_number=i + 1, action="demonstrated_step", description=d) for i, d in enumerate(steps)],
    )


def test_single_site_read_only_browser_run_does_not_pause():
    plan = _browser_plan("arxiv_abstract_fetcher", ["Open the arXiv page", "Read the abstract"], "get this abstract")
    assert _pp.browser_sites(plan) == ["arxiv.org"]
    assert not _pp.needs_confirmation([plan])


def test_run_that_crosses_sites_pauses_and_says_so():
    plan = _browser_plan("summarize_internship_emails", ["Search Gmail", "Paste into ChatGPT"], "summarise my emails")
    assert _pp.browser_sites(plan) == ["mail.google.com", "chatgpt.com"]
    assert _pp.needs_confirmation([plan])
    assert "mail.google.com and chatgpt.com" in _pp.browser_notes(plan)[0]


def test_risky_word_pauses_a_single_site_run():
    plan = _browser_plan("reply_to_recruiter", ["Open Gmail", "Send the reply"], "reply to the recruiter")
    assert _pp.needs_confirmation([plan])
    assert any("send" in n for n in _pp.browser_notes(plan))


def test_describe_includes_sites_and_notes():
    plan = _browser_plan("x", ["Search Gmail", "Paste into ChatGPT"], "go")
    out = _pp.describe(plan)
    assert out["sites"] and out["notes"] and out["changes_files"] is False
