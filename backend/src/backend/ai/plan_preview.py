"""Describe a plan for the user *before* it runs, and flag problems up front.

Two jobs:

* decide whether a plan changes files (and so should be confirmed first), and
* a read-only **preflight**: best-effort warnings such as "this file doesn't
  exist", worked out against the real workspace without touching anything.

Preflight never blocks. It simulates only what earlier steps of the same plan
will create (a folder made in step 1 is fine to move into in step 2); anything
it cannot tell is left alone, because a wrong warning is worse than none.
"""

from __future__ import annotations

import re
from pathlib import PurePosixPath

from backend.executors.browser_policy import sites_named
from backend.executors.fileops import matching_files
from backend.executors.macos import get_safe_path
from backend.models.execution import ExecutionPlan

# Steps that change the disk. Everything else (find_*, verify_exists) only reads.
CHANGING = {
    "create_folder",
    "rename_folder",
    "rename_file",
    "move_file",
    "copy_file",
    "zip_folder",
    "delete_to_trash",
    "move_matching_files",
}

# Which parameter must already exist before the step runs.
_MUST_EXIST = {
    "find_folder": ["folder_path"],
    "find_file": ["file_path"],
    "verify_exists": ["path"],
    "rename_folder": ["folder_path"],
    "rename_file": ["file_path"],
    "zip_folder": ["folder_path"],
    "delete_to_trash": ["path"],
    "move_file": ["source_path", "destination_folder"],
    "copy_file": ["source_path", "destination_folder"],
    "move_matching_files": ["source_folder", "destination_folder"],
}


# Words in a browser skill that suggest it acts on the world, not just reads.
_RISKY = re.compile(
    r"\b(send|reply|post|publish|submit|delete|remove|buy|purchase|pay|checkout|unsubscribe)\b",
    re.IGNORECASE,
)
_REQUEST = re.compile(r'(?:Current user request|Overall user command): "(.*)"')


def _is_browser(plan: ExecutionPlan) -> bool:
    return plan.environment.lower() == "browser"


def _run_text(plan: ExecutionPlan) -> str:
    """What the skill and the user said, without CopyCat's own boilerplate."""

    request = " ".join(_REQUEST.findall(plan.goal))
    steps = " ".join(step.description or "" for step in plan.steps)
    return f"{plan.skill_name} {steps} {request}"


def browser_sites(plan: ExecutionPlan) -> list[str]:
    return sites_named(_run_text(plan)) if _is_browser(plan) else []


def browser_notes(plan: ExecutionPlan) -> list[str]:
    """Plain-language things worth knowing before a browser run starts."""

    if not _is_browser(plan):
        return []
    notes = []
    sites = browser_sites(plan)
    if len(sites) >= 2:
        notes.append(
            f"Moves content between {', '.join(sites[:-1])} and {sites[-1]}: "
            "what it reads on one site goes to the other."
        )
    if match := _RISKY.search(_run_text(plan)):
        notes.append(f"Includes an action that may change things online (\"{match.group(1).lower()}\").")
    return notes


def browser_needs_confirmation(plan: ExecutionPlan) -> bool:
    """Browser runs pause only when they cross sites or may change something online."""

    return _is_browser(plan) and bool(browser_notes(plan))


def changes_files(plan: ExecutionPlan) -> bool:
    """True for a macOS/Windows plan with at least one step that changes files."""

    if plan.environment.lower() == "browser":
        return False
    return any(step.action in CHANGING for step in plan.steps)


def needs_confirmation(plans: list[ExecutionPlan]) -> bool:
    return any(changes_files(plan) or browser_needs_confirmation(plan) for plan in plans)


def _norm(value: str) -> tuple[str, ...]:
    return tuple(p for p in PurePosixPath(str(value).replace("\\", "/")).parts if p not in {"", "."})


def _produced_by(step) -> list[tuple[str, ...]]:
    """Paths a step will create, relative to the workspace."""

    p, a = step.parameters, step.action
    if a == "create_folder" and p.get("folder_path"):
        return [_norm(p["folder_path"])]
    if a in {"move_file", "copy_file"} and p.get("source_path") and p.get("destination_folder"):
        name = _norm(p["source_path"])[-1:]
        return [_norm(p["destination_folder"]) + name]
    if a in {"rename_file", "rename_folder"} and p.get("new_name"):
        key = "file_path" if a == "rename_file" else "folder_path"
        if p.get(key):
            return [_norm(p[key])[:-1] + (p["new_name"],)]
    if a == "zip_folder" and p.get("folder_path"):
        folder = _norm(p["folder_path"])
        name = p.get("archive_name") or f"{folder[-1]}.zip" if folder else None
        return [folder[:-1] + (name,)] if name else []
    return []


def _will_exist(path: tuple[str, ...], produced: list[tuple[str, ...]]) -> bool:
    """True if an earlier step creates `path`, something inside it, or a parent of it
    (making `Sorted/PDFs` also makes `Sorted`)."""

    return any(
        path[: len(made)] == made or made[: len(path)] == path for made in produced
    )


def preflight(plan: ExecutionPlan) -> list[dict]:
    """Warnings about the plan, as {step_number, message}. Read-only."""

    if plan.environment.lower() == "browser":
        return []

    issues: list[dict] = []
    produced: list[tuple[str, ...]] = []

    for step in plan.steps:
        for key in _MUST_EXIST.get(step.action, []):
            value = step.parameters.get(key)
            if not value:
                issues.append({"step_number": step.step_number, "message": f"{key} is missing."})
                continue
            try:
                exists = get_safe_path(value).exists()
            except ValueError:
                issues.append({
                    "step_number": step.step_number,
                    "message": f"{value} is outside your workspace, so it won't be touched.",
                })
                continue
            if not exists and not _will_exist(_norm(value), produced):
                issues.append({"step_number": step.step_number, "message": f"{value} doesn't exist yet."})
        if step.action == "move_matching_files":
            issues.extend(_nothing_to_move(step, produced))
        produced.extend(_produced_by(step))

    return issues


def _nothing_to_move(step, produced: list[tuple[str, ...]]) -> list[dict]:
    """Warn when a pattern matches no file right now (read-only look at the folder)."""

    source, pattern = step.parameters.get("source_folder"), step.parameters.get("pattern")
    if not source or not pattern or _will_exist(_norm(source), produced):
        return []  # missing values and not-yet-created folders are reported elsewhere
    try:
        folder = get_safe_path(source)
        found = folder.is_dir() and bool(matching_files(folder, pattern))
    except (ValueError, OSError):
        return [{"step_number": step.step_number, "message": f"{pattern} isn't a valid file pattern."}]
    if folder.is_dir() and not found:
        return [{"step_number": step.step_number, "message": f"No files in {source} match {pattern} right now."}]
    return []


def describe(plan: ExecutionPlan) -> dict:
    """The plan as the UI shows it: steps, whether they change files, warnings."""

    return {
        "skill_id": plan.skill_id,
        "skill_name": plan.skill_name,
        "environment": plan.environment,
        "goal": plan.goal,
        "changes_files": changes_files(plan),
        "sites": browser_sites(plan),
        "notes": browser_notes(plan),
        "success_criteria": plan.success_criteria,
        "includes_delete": any(s.action == "delete_to_trash" for s in plan.steps),
        "steps": [
            {
                "step_number": s.step_number,
                "action": s.action,
                "description": s.description,
                "parameters": s.parameters,
                "changes": s.action in CHANGING,
            }
            for s in plan.steps
        ],
        "warnings": preflight(plan),
    }
