"""
Bridges a transcribed voice command into the real skill pipeline - the same
resolve -> plan -> execute -> log chain the POST /execute HTTP endpoint uses,
so a voice-triggered request isn't a separate, ad-hoc execution path.
"""

import time
from dataclasses import dataclass

from backend.ai import plan_preview
from backend.ai.orchestrator import orchestrate_skills, plan_skills
from backend.ai.skill_resolver import resolve_skills
from backend.ai.user_reply import Modality, UserReply, build_user_reply
from backend.logging_setup import log
from backend.models.execution import (
    ExecutionPlan,
    ExecutionResult,
    ResolvedSkill,
    ResolvedSkillItem,
    SkillRunResult,
)
from backend.storage.skills import get_accepted_skills


@dataclass
class CommandPipelineResult:
    resolved_skills: list[ResolvedSkillItem]
    reasoning: str
    skill_runs: list[SkillRunResult]
    resolved_skill: ResolvedSkill | None
    execution_plan: ExecutionPlan | None
    execution_result: ExecutionResult | None
    execution_history: dict | None
    reply: UserReply
    stopped_at_order: int | None = None


def _resolve(command, modality, user_id, context):
    """(early_result, resolution, skills_by_id). `early_result` is set when there
    is nothing to run (no skills, or no match) and carries the reply."""

    accepted_skills = get_accepted_skills(user_id=user_id)

    if not accepted_skills:
        reply = build_user_reply(
            command=command,
            modality=modality,
            no_skills=True,
        )
        return _empty_result(reply), None, None

    pipeline_started = time.monotonic()

    resolve_started = time.monotonic()
    resolution = resolve_skills(
        command=command,
        skills=accepted_skills,
        context=context,
    )
    resolve_ms = (time.monotonic() - resolve_started) * 1000

    if resolution is None or not resolution.skills:
        log.info(
            "[copycat.pipeline] resolve finished in %.0fms (no match) total=%.0fms",
            resolve_ms,
            (time.monotonic() - pipeline_started) * 1000,
        )
        reply = build_user_reply(
            command=command,
            modality=modality,
        )
        return _empty_result(reply), None, None

    skills_by_id = {
        skill["id"]: skill for skill in accepted_skills if skill.get("id")
    }

    return None, resolution, skills_by_id


def run_command(
    command: str,
    modality: Modality = "voice",
    *,
    user_id: str | None,
    context: str = "",
) -> CommandPipelineResult:
    """
    Runs `command` through the same pipeline as POST /execute.

    Blocking/synchronous - the browser executor spins up its own event loop
    internally, so call this via asyncio.to_thread from async contexts
    (like the voice session), never directly inside a running event loop.
    """

    pipeline_started = time.monotonic()
    early, resolution, skills_by_id = _resolve(command, modality, user_id, context)
    if early is not None:
        return early
    resolve_ms = (time.monotonic() - pipeline_started) * 1000

    orchestrate_started = time.monotonic()
    orchestration = orchestrate_skills(
        command=command,
        resolution=resolution,
        modality=modality,
        user_id=user_id,
        skills_by_id=skills_by_id,
    )
    orchestrate_ms = (time.monotonic() - orchestrate_started) * 1000
    total_ms = (time.monotonic() - pipeline_started) * 1000

    environments = [item.environment for item in resolution.skills]
    log.info(
        "[copycat.pipeline] resolve=%.0fms orchestrate=%.0fms total=%.0fms "
        "skills=%d envs=%s",
        resolve_ms,
        orchestrate_ms,
        total_ms,
        len(resolution.skills),
        environments,
    )

    return _pipeline_result(resolution, orchestration)


def _pipeline_result(resolution, orchestration) -> CommandPipelineResult:
    first_run = orchestration.runs[0] if orchestration.runs else None
    last_run = orchestration.runs[-1] if orchestration.runs else None

    resolved_skill = (
        resolution.skills[0].to_resolved_skill(reasoning=resolution.reasoning)
        if resolution.skills
        else None
    )

    return CommandPipelineResult(
        resolved_skills=resolution.skills,
        reasoning=resolution.reasoning,
        skill_runs=orchestration.runs,
        resolved_skill=resolved_skill,
        execution_plan=first_run.execution_plan if first_run else None,
        execution_result=last_run.execution_result if last_run else None,
        execution_history=last_run.execution_history if last_run else None,
        reply=orchestration.reply,
        stopped_at_order=orchestration.stopped_at_order,
    )


@dataclass
class PreviewOutcome:
    """A planned command that is waiting for the user's go-ahead."""

    resolution: object
    planned: list
    plans: list[ExecutionPlan]


def preview_command(
    command: str,
    modality: Modality = "text",
    *,
    user_id: str | None,
    context: str = "",
) -> "PreviewOutcome | CommandPipelineResult":
    """Resolve and plan `command`. Runs it straight away unless it changes files.

    Returns a `PreviewOutcome` when the plan changes files (the caller asks the
    user first), otherwise the finished `CommandPipelineResult`: read-only and
    browser plans do not need a confirmation step.
    """

    early, resolution, skills_by_id = _resolve(command, modality, user_id, context)
    if early is not None:
        return early

    planned = plan_skills(
        command=command, resolution=resolution, skills_by_id=skills_by_id
    )
    plans = [p.execution_plan for p in planned]

    if plan_preview.needs_confirmation(plans):
        return PreviewOutcome(resolution=resolution, planned=planned, plans=plans)

    orchestration = orchestrate_skills(
        command=command,
        resolution=resolution,
        modality=modality,
        user_id=user_id,
        skills_by_id=skills_by_id,
        preplanned=planned,
    )
    return _pipeline_result(resolution, orchestration)


def run_planned(
    command: str,
    modality: Modality,
    *,
    user_id: str | None,
    resolution,
    planned: list,
) -> CommandPipelineResult:
    """Run exactly the plans the user confirmed (no second planning call)."""

    skills_by_id = {
        skill["id"]: skill
        for skill in get_accepted_skills(user_id=user_id)
        if skill.get("id")
    }
    orchestration = orchestrate_skills(
        command=command,
        resolution=resolution,
        modality=modality,
        user_id=user_id,
        skills_by_id=skills_by_id,
        preplanned=planned,
    )
    return _pipeline_result(resolution, orchestration)


def _empty_result(reply: UserReply) -> CommandPipelineResult:
    return CommandPipelineResult(
        resolved_skills=[],
        reasoning="",
        skill_runs=[],
        resolved_skill=None,
        execution_plan=None,
        execution_result=None,
        execution_history=None,
        reply=reply,
    )
