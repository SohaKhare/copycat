"""
User-chosen workspace folder for file operations.

Resolution order: saved setting (backend/.copycat/settings.json, written by
PUT /settings/workspace) -> COPYCAT_WORKSPACE env var -> ~/CopyCatWorkspace.
All executors and the planner read it through get_workspace(), so a change
takes effect on the next run without a restart.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from backend.env_config import clean_env, ensure_env_loaded

_SETTINGS_FILE = Path(__file__).resolve().parents[2] / ".copycat" / "settings.json"
DEFAULT_WORKSPACE = Path.home() / "CopyCatWorkspace"


class WorkspaceError(ValueError):
    """The requested workspace folder is not acceptable."""


def _read_saved() -> str | None:
    try:
        return json.loads(_SETTINGS_FILE.read_text()).get("workspace") or None
    except (OSError, ValueError):
        return None


def get_workspace() -> Path:
    ensure_env_loaded()
    configured = _read_saved() or clean_env(os.getenv("COPYCAT_WORKSPACE"))
    path = Path(configured).expanduser() if configured else DEFAULT_WORKSPACE
    return path.resolve()


def _validate(path: Path) -> None:
    home = Path.home().resolve()
    if path == Path(path.anchor) or path.parent == path:
        raise WorkspaceError("Choose a folder, not a drive or filesystem root.")
    if path == home or path in home.parents:
        raise WorkspaceError(
            "Choose a dedicated folder inside your home directory, "
            "not the home directory itself."
        )
    if path.exists() and not path.is_dir():
        raise WorkspaceError("That path is a file, not a folder.")


def set_workspace(raw_path: str) -> Path:
    """Validate, create if needed, and persist the workspace folder."""

    if not raw_path or not raw_path.strip():
        raise WorkspaceError("Enter a folder path.")

    path = Path(raw_path.strip().strip('"').strip("'")).expanduser()
    if not path.is_absolute():
        raise WorkspaceError("Use an absolute path (e.g. /Users/you/Documents/CopyCat).")
    path = path.resolve()
    _validate(path)

    try:
        path.mkdir(parents=True, exist_ok=True)
        _SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
        _SETTINGS_FILE.write_text(json.dumps({"workspace": str(path)}))
    except OSError as error:
        raise WorkspaceError(f"Could not use that folder: {error}") from error

    return path
