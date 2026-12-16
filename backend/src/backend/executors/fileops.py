"""Shared file-operation layer for the macOS and Windows executors.

Adds, on top of the per-OS verbs:

* richer verbs: ``copy_file``, ``rename_file``, ``delete_to_trash``, ``zip_folder``,
  and ``move_matching_files`` (one step for "every PDF in this folder")
* **per-step verification**: after a step runs, check the post-condition on disk
  (the file really is at the destination, the archive really opens, ...). A step
  whose check fails is reported as failed rather than silently trusted.
* an **undo journal**: every step records how to reverse itself. Undo entries are
  derived from the step's own result, so they need no extra bookkeeping, and they
  are re-validated against the workspace before being applied (they are stored in
  the database, so they are treated as untrusted input).
* a **runner** that stops at the first failure and reports ``failed_step`` so a
  run can be resumed from there.

Nothing here deletes data permanently: ``delete_to_trash`` moves into a
workspace-local ``.copycat-trash`` folder, which is what makes it undoable.
"""

from __future__ import annotations

import fnmatch
import shutil
import time
import uuid
import zipfile
from pathlib import Path
from typing import Callable

from backend.models.execution import ExecutionPlan, ExecutionResult
from backend.workspace import get_workspace

TRASH_DIR = ".copycat-trash"

# Trashed items older than this are deleted for good, so the trash cannot grow
# forever. An undo of a run older than this reports the item as already gone.
TRASH_MAX_AGE_DAYS = 30

NEW_VERBS = {
    "copy_file",
    "rename_file",
    "delete_to_trash",
    "zip_folder",
    "move_matching_files",
}

# One step may move at most this many files. Past it the step fails untouched
# instead of half-doing a very large job; the user can narrow the pattern.
MAX_MATCHES = 500

SafePath = Callable[[str], Path]


class VerificationError(Exception):
    """A step ran but its expected result is not on disk."""


def _need(parameters: dict, key: str) -> str:
    value = parameters.get(key)
    if not value:
        raise ValueError(f"{key} is required.")
    return value


def _plain_name(name: str) -> str:
    """A new file name must stay in its folder: no separators, no '..'."""

    if name in {".", ".."} or "/" in name or "\\" in name:
        raise ValueError("new_name must be a plain name without folders.")
    return name


# --- new verbs -------------------------------------------------------------


def copy_file(parameters: dict, safe_path: SafePath) -> dict:
    source = safe_path(_need(parameters, "source_path"))
    folder = safe_path(_need(parameters, "destination_folder"))

    if not source.is_file():
        raise FileNotFoundError(f"File not found: {parameters['source_path']}")
    if not folder.is_dir():
        raise FileNotFoundError(
            f"Destination folder not found: {parameters['destination_folder']}"
        )

    destination = folder / source.name
    if destination.exists():
        raise FileExistsError("A file with the same name already exists in destination.")

    shutil.copy2(source, destination)
    return {"copied": True, "source": str(source), "destination": str(destination)}


def rename_file(parameters: dict, safe_path: SafePath) -> dict:
    source = safe_path(_need(parameters, "file_path"))
    new_name = _plain_name(_need(parameters, "new_name"))

    if not source.is_file():
        raise FileNotFoundError(f"File not found: {parameters['file_path']}")

    destination = source.parent / new_name
    if destination.exists():
        raise FileExistsError(f"A file named '{new_name}' already exists.")

    source.rename(destination)
    return {"renamed": True, "old_path": str(source), "new_path": str(destination)}


def delete_to_trash(parameters: dict, safe_path: SafePath) -> dict:
    """Move a file or folder into the workspace trash. Never deletes for good."""

    target = safe_path(_need(parameters, "path"))
    workspace = get_workspace()

    if not target.exists():
        raise FileNotFoundError(f"Path does not exist: {parameters['path']}")
    if target == workspace:
        raise ValueError("The workspace itself cannot be deleted.")
    trash_root = workspace / TRASH_DIR
    if target == trash_root or trash_root in target.parents:
        raise ValueError("That item is already in the trash.")

    slot = trash_root / uuid.uuid4().hex[:8]
    slot.mkdir(parents=True)
    trash_path = slot / target.name
    shutil.move(str(target), str(trash_path))
    return {"trashed": True, "original": str(target), "trash_path": str(trash_path)}


def zip_folder(parameters: dict, safe_path: SafePath) -> dict:
    folder = safe_path(_need(parameters, "folder_path"))

    if not folder.is_dir():
        raise FileNotFoundError(f"Folder not found: {parameters['folder_path']}")

    name = _plain_name(parameters.get("archive_name") or f"{folder.name}.zip")
    if not name.lower().endswith(".zip"):
        name += ".zip"

    archive = folder.parent / name
    if archive.exists():
        raise FileExistsError(f"An archive named '{name}' already exists.")

    # Build next to the target first so a half-written archive never appears
    # under its final name, and so it is never swept up into itself.
    temp_base = folder.parent / f".{uuid.uuid4().hex[:8]}"
    made = shutil.make_archive(str(temp_base), "zip", root_dir=folder)
    Path(made).rename(archive)
    return {"zipped": True, "archive": str(archive)}


def matching_files(folder: Path, pattern: str) -> list[Path]:
    """Files directly inside ``folder`` whose name matches ``pattern``, sorted.

    The pattern is a filename glob (``*.pdf``, ``os*``), matched without regard
    to case. It cannot contain folders. Subfolders, hidden files and symlinks
    are never matched, so nothing is reached outside the folder.
    """

    if not pattern or pattern in {".", ".."} or "/" in pattern or "\\" in pattern:
        raise ValueError("pattern must be a file name pattern such as *.pdf, without folders.")
    wanted = pattern.lower()
    return sorted(
        entry
        for entry in folder.iterdir()
        if not entry.name.startswith(".")
        and not entry.is_symlink()
        and entry.is_file()
        and fnmatch.fnmatchcase(entry.name.lower(), wanted)
    )


def move_matching_files(parameters: dict, safe_path: SafePath) -> dict:
    """Move every file in a folder that matches a pattern into another folder.

    Existing files are never overwritten: a name already in the destination is
    skipped and reported. Finding nothing to move is not an error (the folder
    may simply be tidy already), so the step succeeds with an empty list.
    """

    source = safe_path(_need(parameters, "source_folder"))
    destination = safe_path(_need(parameters, "destination_folder"))
    pattern = _need(parameters, "pattern")

    if not source.is_dir():
        raise FileNotFoundError(f"Source folder not found: {parameters['source_folder']}")
    if not destination.is_dir():
        raise FileNotFoundError(
            f"Destination folder not found: {parameters['destination_folder']}"
        )

    matches = matching_files(source, pattern)
    if len(matches) > MAX_MATCHES:
        raise ValueError(
            f"{len(matches)} files match {pattern}, which is more than the {MAX_MATCHES} "
            "one step may move. Use a narrower pattern."
        )

    moved: list[dict] = []
    skipped: list[dict] = []
    for file in matches:
        target = destination / file.name
        if target.exists():
            skipped.append({"name": file.name, "reason": "already in the destination"})
            continue
        shutil.move(str(file), str(target))
        moved.append({"source": str(file), "destination": str(target)})

    return {
        "moved": moved,
        "skipped": skipped,
        "count": len(moved),
        "pattern": pattern,
        "source_folder": str(source),
        "destination_folder": str(destination),
    }


_NEW = {
    "copy_file": copy_file,
    "rename_file": rename_file,
    "delete_to_trash": delete_to_trash,
    "zip_folder": zip_folder,
    "move_matching_files": move_matching_files,
}


def run_new_verb(action: str, parameters: dict, safe_path: SafePath) -> dict:
    return _NEW[action](parameters, safe_path)


# --- verification ----------------------------------------------------------


def verify_step(action: str, result: dict) -> bool:
    """Check the step's post-condition. Returns True when a check ran.

    Raises ``VerificationError`` when the check fails. Read-only verbs have no
    post-condition and return False.
    """

    def exists(key: str) -> Path:
        path = Path(result[key])
        if not path.exists():
            raise VerificationError(f"Expected {path.name} to exist, but it does not.")
        return path

    def gone(key: str) -> None:
        path = Path(result[key])
        if path.exists():
            raise VerificationError(f"Expected {path.name} to be gone, but it is still there.")

    if action == "move_file":
        exists("destination")
        gone("source")
    elif action == "move_matching_files":
        for item in result["moved"]:
            if not Path(item["destination"]).exists():
                raise VerificationError(f"Expected {Path(item['destination']).name} to be moved, but it is missing.")
            if Path(item["source"]).exists():
                raise VerificationError(f"Expected {Path(item['source']).name} to be gone, but it is still there.")
    elif action == "create_folder":
        if not exists("path").is_dir():
            raise VerificationError("Expected a folder, found something else.")
    elif action in {"rename_folder", "rename_file"}:
        exists("new_path")
        gone("old_path")
    elif action == "copy_file":
        source, destination = exists("source"), exists("destination")
        if source.stat().st_size != destination.stat().st_size:
            raise VerificationError("The copy is not the same size as the original.")
    elif action == "delete_to_trash":
        gone("original")
        exists("trash_path")
    elif action == "zip_folder":
        archive = exists("archive")
        if not zipfile.is_zipfile(archive) or zipfile.ZipFile(archive).testzip() is not None:
            raise VerificationError("The archive could not be opened.")
    else:
        return False
    return True


# --- undo ------------------------------------------------------------------


def undo_for(action: str, result: dict) -> dict | None:
    """How to reverse a step, derived from its own result. None if not reversible."""

    if action == "move_file":
        return {"op": "move", "from": result["destination"], "to": result["source"]}
    if action in {"rename_folder", "rename_file"}:
        return {"op": "move", "from": result["new_path"], "to": result["old_path"]}
    if action == "delete_to_trash":
        return {"op": "move", "from": result["trash_path"], "to": result["original"]}
    if action == "move_matching_files":
        if not result.get("moved"):
            return None
        return {
            "op": "move_many",
            "moves": [{"from": m["destination"], "to": m["source"]} for m in result["moved"]],
        }
    if action == "create_folder" and result.get("created"):
        paths = result.get("created_paths") or [result["path"]]
        return {"op": "rmdir", "path": paths[0], "paths": paths}
    if action == "copy_file":
        return {"op": "remove_file", "path": result["destination"]}
    if action == "zip_folder":
        return {"op": "remove_file", "path": result["archive"]}
    return None


def _inside_workspace(value: str) -> Path:
    """Resolve a stored path and refuse anything outside the workspace."""

    workspace = get_workspace()
    path = Path(value).resolve()
    if path != workspace and workspace not in path.parents:
        raise ValueError("Undo target is outside the workspace.")
    return path


def purge_trash(max_age_days: int = TRASH_MAX_AGE_DAYS, *, now: float | None = None) -> int:
    """Permanently remove trash slots older than ``max_age_days``. Returns how many.

    Only direct children of the workspace trash folder are touched, and only
    real directories (a symlink is unlinked, never followed). Never raises: a
    slot that cannot be removed is skipped and tried again next time.
    """

    trash_root = get_workspace() / TRASH_DIR
    if not trash_root.is_dir() or trash_root.is_symlink():
        return 0
    cutoff = (time.time() if now is None else now) - max_age_days * 86400
    removed = 0
    for slot in trash_root.iterdir():
        try:
            if slot.lstat().st_mtime >= cutoff:
                continue
            if slot.is_symlink() or slot.is_file():
                slot.unlink()
            else:
                shutil.rmtree(slot)
            removed += 1
        except OSError:
            continue
    return removed


def _drop_empty_trash_slot(folder: Path) -> None:
    """After restoring from the trash, remove the now-empty per-item slot folder."""

    trash_root = get_workspace() / TRASH_DIR
    if folder.parent == trash_root and folder.is_dir() and not any(folder.iterdir()):
        folder.rmdir()


def apply_undo(entry: dict) -> dict:
    """Apply one undo entry. Never raises; reports ok / skipped with a reason."""

    try:
        op = entry.get("op")

        if op == "move":
            source, target = _inside_workspace(entry["from"]), _inside_workspace(entry["to"])
            if not source.exists():
                return {"ok": False, "reason": f"{source.name} is no longer there."}
            if target.exists():
                return {"ok": False, "reason": f"{target.name} already exists."}
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(source), str(target))
            _drop_empty_trash_slot(source.parent)
            return {"ok": True, "restored": str(target)}

        if op == "move_many":
            restored, problems = [], []
            for move in reversed(entry.get("moves") or []):
                source, target = _inside_workspace(move["from"]), _inside_workspace(move["to"])
                if not source.exists():
                    problems.append(f"{source.name} is no longer there.")
                elif target.exists():
                    problems.append(f"{target.name} already exists.")
                else:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.move(str(source), str(target))
                    restored.append(str(target))
            if problems:
                return {
                    "ok": False,
                    "reason": f"Restored {len(restored)}; {problems[0]}"
                    + (f" (and {len(problems) - 1} more)" if len(problems) > 1 else ""),
                    "restored": restored,
                }
            return {"ok": True, "restored": restored}

        if op == "rmdir":
            paths = entry.get("paths") or [entry["path"]]
            removed = []
            for value in paths:  # deepest first
                path = _inside_workspace(value)
                if not path.is_dir():
                    return {"ok": False, "reason": f"{path.name} is no longer there."}
                if any(path.iterdir()):
                    return {"ok": False, "reason": f"{path.name} is not empty, so it was kept."}
                path.rmdir()
                removed.append(str(path))
            return {"ok": True, "removed": removed[0] if len(removed) == 1 else removed}

        if op == "remove_file":
            path = _inside_workspace(entry["path"])
            if not path.is_file():
                return {"ok": False, "reason": f"{path.name} is no longer there."}
            path.unlink()
            return {"ok": True, "removed": str(path)}

        return {"ok": False, "reason": "Unknown undo operation."}

    except Exception as error:  # noqa: BLE001 - undo must always report, not crash
        return {"ok": False, "reason": str(error)}


def undo_steps(steps: list[dict]) -> list[dict]:
    """Undo a run's steps, newest first. Returns one outcome per reversible step."""

    outcomes = []
    for step in reversed(steps):
        entry = step.get("undo")
        if not entry:
            continue
        outcome = apply_undo(entry)
        outcome["step_number"] = step.get("step_number")
        outcome["action"] = step.get("action")
        outcomes.append(outcome)
    return outcomes


# --- runner ----------------------------------------------------------------


def _missing_folders(value: str) -> list[Path]:
    """Folders a create_folder will have to make, deepest first. Empty if the
    path is outside the workspace (the step itself will reject it)."""

    workspace = get_workspace()
    target = (workspace / value).resolve()
    if target != workspace and workspace not in target.parents:
        return []
    missing = []
    while target != workspace and not target.exists():
        missing.append(target)
        target = target.parent
    return missing


def run_file_plan(
    plan: ExecutionPlan,
    *,
    label: str,
    execute_step: Callable[[str, dict], dict],
) -> ExecutionResult:
    """Run a plan step by step: execute, verify, record undo, stop at first failure."""

    steps: list[dict] = []

    for step in plan.steps:
        entry = {
            "step_number": step.step_number,
            "action": step.action,
            "description": step.description,
        }
        result: dict | None = None
        will_create = (
            _missing_folders(str(step.parameters.get("folder_path") or ""))
            if step.action == "create_folder" and step.parameters.get("folder_path")
            else []
        )

        try:
            result = execute_step(step.action, step.parameters)
            if will_create and isinstance(result, dict) and result.get("created"):
                result = {**result, "created_paths": [str(p) for p in will_create]}
            entry["verified"] = verify_step(step.action, result)
            entry.update(success=True, result=result, undo=undo_for(step.action, result))
            steps.append(entry)

        except Exception as error:  # noqa: BLE001 - reported per step
            entry.update(success=False, verified=False, error=str(error))
            if result is not None:
                # The step ran but failed its check: keep it undoable.
                entry["result"] = result
                entry["undo"] = undo_for(step.action, result)
            steps.append(entry)

            return ExecutionResult(
                success=False,
                message=f"{label} execution failed: {error}",
                skill_id=plan.skill_id,
                details={
                    "workspace": str(get_workspace()),
                    "steps": steps,
                    "completed_steps": [s for s in steps if s["success"]],
                    "failed_step": step.step_number,
                    "undoable": any(s.get("undo") for s in steps),
                },
            )

    return ExecutionResult(
        success=True,
        message=f"{label} execution completed successfully.",
        skill_id=plan.skill_id,
        details={
            "workspace": str(get_workspace()),
            "steps": steps,
            "failed_step": None,
            "undoable": any(s.get("undo") for s in steps),
        },
    )
