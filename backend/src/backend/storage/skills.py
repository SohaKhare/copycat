"""Skill persistence, always scoped to one user.

Every function takes a required keyword-only ``user_id`` (no default, so a
forgotten argument is a TypeError, not a data leak). ``user_id=None`` means
auth is disabled (single-user mode) and rows are not scoped.
"""

from postgrest.exceptions import APIError

from backend.database.supabase import supabase
from backend.logging_setup import log
from backend.models.skill import Skill


def _scoped(query, user_id: str | None):
    return query.eq("user_id", user_id) if user_id else query


def create_skill(skill: Skill, *, user_id: str | None):
    data = {
        "name": skill.name,
        "description": skill.description,
        "steps": skill.steps,
        "environment": skill.environment,
        "confidence": skill.confidence,
        "status": skill.status,
        "tested": skill.tested,
    }
    if user_id:
        data["user_id"] = user_id

    if skill.success_criteria:
        data["success_criteria"] = skill.success_criteria

    try:
        response = supabase.table("skills").insert(data).execute()
    except APIError as error:
        if "success_criteria" not in str(error):
            raise
        # Database not migrated yet (supabase/schema.sql): save the skill anyway.
        log.warning("skills.success_criteria column is missing; saving without it")
        data.pop("success_criteria", None)
        response = supabase.table("skills").insert(data).execute()

    return response.data[0]


def get_skills(*, user_id: str | None):
    response = (
        _scoped(supabase.table("skills").select("*"), user_id)
        .order("created_at", desc=True)
        .execute()
    )

    return response.data


def get_accepted_skills(*, user_id: str | None):
    response = (
        _scoped(supabase.table("skills").select("*"), user_id)
        .eq("status", "accepted")
        .execute()
    )

    return response.data


def get_skill(skill_id: str, *, user_id: str | None):
    response = (
        _scoped(supabase.table("skills").select("*"), user_id)
        .eq("id", skill_id)
        .execute()
    )

    if not response.data:
        return None

    return response.data[0]


def update_skill(skill_id: str, data: dict, *, user_id: str | None):
    response = (
        _scoped(supabase.table("skills").update(data), user_id)
        .eq("id", skill_id)
        .execute()
    )

    if not response.data:
        return None

    return response.data[0]


def delete_skill(skill_id: str, *, user_id: str | None):
    response = (
        _scoped(supabase.table("skills").delete(), user_id)
        .eq("id", skill_id)
        .execute()
    )

    return len(response.data) > 0
