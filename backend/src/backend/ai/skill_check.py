"""Check a freshly taught file skill against what CopyCat can actually run.

Teaching is free-form: Gemini writes steps like "Identify all PDF files", which
no verb can do, and the failure only showed up later when the skill was run.
This module checks every step of a desktop (macOS/Windows) skill against the
real verbs at teach time:

* the action must be one of the supported verbs,
* the step's ``observed_data`` must carry that verb's required parameters.

``repair_skills`` gives the model one chance to fix what is wrong, then
whatever still fails is returned as plain-language warnings for the review
screen. Nothing here blocks a skill from being saved: a warning is advice, and
browser skills are never touched (their steps are free-form by design).
"""

from __future__ import annotations

import json
import logging
import os

from backend.ai.gemini_client import call_gemini
from backend.models.learning import CandidateSkill, CandidateSkillStep

log = logging.getLogger(__name__)

# verb -> parameters its step must provide.
VERB_PARAMS: dict[str, tuple[str, ...]] = {
    "find_folder": ("folder_path",),
    "find_file": ("file_path",),
    "create_folder": ("folder_path",),
    "rename_folder": ("folder_path", "new_name"),
    "rename_file": ("file_path", "new_name"),
    "move_file": ("source_path", "destination_folder"),
    "copy_file": ("source_path", "destination_folder"),
    "delete_to_trash": ("path",),
    "zip_folder": ("folder_path",),
    "move_matching_files": ("source_folder", "pattern", "destination_folder"),
    "verify_exists": ("path",),
}

DESKTOP = {"macos", "windows"}
_GLOB = set("*?[")
_SINGLE_FILE = {"find_file": "file_path", "move_file": "source_path", "copy_file": "source_path"}


def verb_guide() -> str:
    """Prompt text listing every verb with its parameter names."""

    lines = [f"- {verb}: {', '.join(params)}" for verb, params in VERB_PARAMS.items()]
    return "\n".join(lines)


def teach_note() -> str:
    """Extra teach-prompt text so desktop skills are written in runnable verbs."""

    from backend.ai.environment import desktop_environment

    if desktop_environment() is None:
        return ""
    return (
        "\nFor a skill whose environment is not browser, every step's action MUST be "
        "one of these, with exactly these keys in observed_data (paths relative to "
        "the workspace):\n"
        + verb_guide()
        + "\nYou cannot list a folder or loop over files. To act on every file of a "
        "kind (every PDF, every file starting with \"os\"), use ONE move_matching_files "
        "step per group, with a file NAME pattern such as *.pdf; create the "
        "destination folder first with create_folder.\n"
    )


def step_problems(step: CandidateSkillStep) -> list[str]:
    """What is wrong with one step, in plain words (empty when it is fine)."""

    action = (step.action or "").strip()
    if action not in VERB_PARAMS:
        return [
            f"“{action or 'unnamed'}” isn't something CopyCat can do on files. "
            "It can only use: " + ", ".join(VERB_PARAMS) + "."
        ]

    data = step.observed_data or {}
    problems = []
    missing = [key for key in VERB_PARAMS[action] if not str(data.get(key) or "").strip()]
    if missing:
        problems.append(f"{action} needs {', '.join(missing)}.")

    key = _SINGLE_FILE.get(action)
    if key and any(ch in str(data.get(key) or "") for ch in _GLOB):
        problems.append(
            f"{action} works on one file, but {key} looks like a pattern; "
            "use move_matching_files for every file of a kind."
        )
    return problems


def skill_problems(skill: CandidateSkill) -> list[dict]:
    """Every problem in a desktop skill as ``{step_number, message}``."""

    if skill.environment.lower() not in DESKTOP:
        return []
    found = []
    for step in skill.steps:
        for message in step_problems(step):
            found.append({"step_number": step.step_number, "message": message})
    return found


def _repair_prompt(skill: CandidateSkill, problems: list[dict]) -> str:
    listed = "\n".join(f"- step {p['step_number']}: {p['message']}" for p in problems)
    return f"""
You are fixing a skill CopyCat just learned. CopyCat can only run these file
actions, each with these keys inside observed_data:

{verb_guide()}

It cannot list a folder or loop over files. To act on every file of a kind, use
ONE move_matching_files step per group (pattern is a file NAME pattern such as
*.pdf; destination_folder must exist, so add a create_folder step first).
All paths are relative to the workspace.

CURRENT SKILL:
{json.dumps(skill.model_dump(), indent=2)}

PROBLEMS FOUND:
{listed}

Rewrite the steps so every step uses one of those actions with all of its keys,
keeping the skill's meaning and the user's folder names. Do not add unrelated
steps. Return ONLY a JSON array of steps, each shaped like:
{{"step_number": 1, "action": "...", "description": "...", "observed_data": {{}}}}
"""


def _parse_steps(text: str) -> list[CandidateSkillStep]:
    from backend.ai.planner import clean_json_response

    data = json.loads(clean_json_response(text or ""))
    if isinstance(data, dict):
        data = data.get("steps", [])
    return [CandidateSkillStep(**item) for item in data]


def repair_skills(skills: list[CandidateSkill]) -> list[dict]:
    """Fix what can be fixed with one model call per skill; return what is left.

    Never raises: if the repair call or its answer is unusable the original
    steps are kept and their problems are reported instead.
    """

    warnings: list[dict] = []
    model = os.getenv("ANALYSIS_MODEL", "gemini-3.1-flash-lite")
    for skill in skills:
        problems = skill_problems(skill)
        if problems:
            try:
                response = call_gemini(model=model, contents=_repair_prompt(skill, problems))
                fixed = _parse_steps(response.text)
                if fixed:
                    skill.steps = fixed
                    log.info("skill %r repaired (%d problem(s))", skill.name, len(problems))
            except Exception:
                log.warning("skill %r repair failed; keeping original steps", skill.name, exc_info=True)
            problems = skill_problems(skill)
        for problem in problems:
            warnings.append({"skill_name": skill.name, **problem})
    return warnings
