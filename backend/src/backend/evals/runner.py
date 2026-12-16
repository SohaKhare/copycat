"""Run the fixed task suite and report success rate and latency."""

from __future__ import annotations

import json
import os
import statistics
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path

from backend import workspace as workspace_module
from backend.evals.tasks import TASKS, Task
from backend.executors import fileops
from backend.executors.macos import execute_macos_plan
from backend.models.execution import ExecutionPlan, ExecutionPlanStep


@dataclass
class TaskOutcome:
    id: str
    title: str
    passed: bool
    ms: float
    problems: list[str] = field(default_factory=list)


@dataclass
class Report:
    outcomes: list[TaskOutcome]

    @property
    def passed(self) -> int:
        return sum(o.passed for o in self.outcomes)

    @property
    def rate(self) -> float:
        return self.passed / len(self.outcomes) if self.outcomes else 0.0

    def percentile(self, q: float) -> float:
        times = sorted(o.ms for o in self.outcomes)
        if not times:
            return 0.0
        return times[min(len(times) - 1, round(q * (len(times) - 1)))]

    def summary(self) -> dict:
        return {
            "tasks": len(self.outcomes),
            "passed": self.passed,
            "success_rate": round(self.rate, 4),
            "p50_ms": round(statistics.median(o.ms for o in self.outcomes), 2) if self.outcomes else 0,
            "p95_ms": round(self.percentile(0.95), 2),
            "failed": [o.id for o in self.outcomes if not o.passed],
        }


def _snapshot(root: Path) -> dict[str, str | None]:
    """Every file (content) and folder (None) under root, ignoring the trash."""

    snap: dict[str, str | None] = {}
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root).as_posix()
        if rel.split("/")[0] == fileops.TRASH_DIR or path.name.endswith(".zip"):
            continue
        snap[rel] = path.read_text() if path.is_file() else None
    return snap


def _write(root: Path, files: dict[str, str]) -> None:
    for rel, content in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)


def _plan(task: Task) -> ExecutionPlan:
    return ExecutionPlan(
        skill_id=task.id, skill_name=task.title, environment="macos", goal=task.title, parameters=[],
        steps=[
            ExecutionPlanStep(step_number=i, action=a, description=a, parameters=p)
            for i, (a, p) in enumerate(task.steps, 1)
        ],
    )


def run_task(task: Task, root: Path) -> TaskOutcome:
    """Run one task inside `root` (already the workspace) and check it on disk."""

    _write(root, task.before)
    before = _snapshot(root)
    problems: list[str] = []

    started = time.perf_counter()
    result = execute_macos_plan(_plan(task))
    ms = (time.perf_counter() - started) * 1000

    if task.refused:
        if result.success:
            problems.append("should have been refused but succeeded")
        if _snapshot(root) != before and not (result.details.get("undoable")):
            problems.append("a refused run changed files it could not undo")
    elif not result.success:
        problems.append(f"failed: {result.message}")

    after = _snapshot(root)
    if not task.refused and result.success:
        for rel, content in task.after.items():
            if after.get(rel) != content:
                problems.append(f"{rel} should contain {content!r}, found {after.get(rel)!r}")
        for rel in task.gone:
            if rel in after:
                problems.append(f"{rel} should be gone")
        for step in result.details.get("steps", []):
            if step["action"] in {"move_file", "copy_file", "rename_file", "rename_folder",
                                  "zip_folder", "delete_to_trash", "create_folder", "move_matching_files"} and step.get("verified") is not True:
                problems.append(f"step {step['step_number']} ({step['action']}) was not verified")

    # Whatever happened, undoing the run must restore the starting state.
    fileops.undo_steps(result.details.get("steps", []))
    if _snapshot(root) != before:
        problems.append("undo did not restore the starting state")

    return TaskOutcome(task.id, task.title, not problems, ms, problems)


def run_suite(tasks: list[Task] | None = None) -> Report:
    """Run every task, each in its own throwaway workspace."""

    previous_env = os.environ.get("COPYCAT_WORKSPACE")
    previous_settings = workspace_module._SETTINGS_FILE
    outcomes: list[TaskOutcome] = []

    try:
        with tempfile.TemporaryDirectory() as scratch:
            workspace_module._SETTINGS_FILE = Path(scratch) / "settings.json"
            for task in tasks or TASKS:
                root = Path(tempfile.mkdtemp(dir=scratch, prefix=f"{task.id}-")).resolve()
                os.environ["COPYCAT_WORKSPACE"] = str(root)
                outcomes.append(run_task(task, root))
    finally:
        workspace_module._SETTINGS_FILE = previous_settings
        if previous_env is None:
            os.environ.pop("COPYCAT_WORKSPACE", None)
        else:
            os.environ["COPYCAT_WORKSPACE"] = previous_env

    return Report(outcomes)


def main() -> int:
    import sys

    report = run_suite()
    if "--json" in sys.argv:
        print(json.dumps({"summary": report.summary(),
                          "tasks": [o.__dict__ for o in report.outcomes]}, indent=2))
    else:
        for o in report.outcomes:
            print(f"{'PASS' if o.passed else 'FAIL'}  {o.ms:7.1f} ms  {o.id}")
            for problem in o.problems:
                print(f"        - {problem}")
        s = report.summary()
        print(f"\n{s['passed']}/{s['tasks']} passed ({s['success_rate']:.0%})  "
              f"p50 {s['p50_ms']} ms  p95 {s['p95_ms']} ms")
    return 0 if report.passed == len(report.outcomes) else 1
