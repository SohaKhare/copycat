"""The fixed task suite is a regression gate: every task must pass."""

from backend.evals.runner import run_suite
from backend.evals.tasks import TASKS


def test_task_ids_are_unique_and_the_suite_is_not_trivial():
    ids = [t.id for t in TASKS]
    assert len(ids) == len(set(ids)) and len(ids) >= 20
    assert any(t.refused for t in TASKS) and any(not t.refused for t in TASKS)


def test_every_task_passes_and_every_undo_restores_the_start():
    report = run_suite()
    failures = {o.id: o.problems for o in report.outcomes if not o.passed}
    assert failures == {}
    assert report.summary()["success_rate"] == 1.0


def test_the_suite_does_not_leak_into_the_real_workspace(tmp_path, monkeypatch):
    import os

    monkeypatch.setenv("COPYCAT_WORKSPACE", str(tmp_path))
    run_suite()
    assert os.environ["COPYCAT_WORKSPACE"] == str(tmp_path)
    assert list(tmp_path.iterdir()) == []
