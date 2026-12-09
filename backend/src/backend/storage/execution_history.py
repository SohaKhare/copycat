"""Execution history persistence, always scoped to one user.

``user_id`` is required and keyword-only; ``None`` means auth is disabled
(single-user mode) and rows are not scoped.
"""

from backend.database.supabase import supabase


def _scoped(query, user_id: str | None):
    return query.eq("user_id", user_id) if user_id else query


def save_execution(
    command: str,
    skill_id: str,
    skill_name: str,
    environment: str,
    success: bool,
    execution_plan: dict,
    execution_result: dict,
    *,
    user_id: str | None,
):
    """
    Save an execution record to Supabase.
    """

    data = {
        "command": command,
        "skill_id": skill_id,
        "skill_name": skill_name,
        "environment": environment,
        "success": success,
        "execution_plan": execution_plan,
        "execution_result": execution_result,
    }
    if user_id:
        data["user_id"] = user_id

    response = (
        supabase
        .table("execution_history")
        .insert(data)
        .execute()
    )

    return response.data[0]


def get_execution_history(*, user_id: str | None):
    """
    Retrieve execution history,
    newest first.
    """

    response = (
        _scoped(supabase.table("execution_history").select("*"), user_id)
        .order(
            "created_at",
            desc=True,
        )
        .execute()
    )

    return response.data


def get_execution(
    execution_id: str,
    *,
    user_id: str | None,
):
    """
    Retrieve one execution record.
    """

    response = (
        _scoped(supabase.table("execution_history").select("*"), user_id)
        .eq(
            "id",
            execution_id,
        )
        .execute()
    )

    if not response.data:
        return None

    return response.data[0]


def update_execution_result(
    execution_id: str,
    execution_result: dict,
    *,
    user_id: str | None,
):
    """
    Replace the stored result of one execution (used to record an undo).
    """

    response = (
        _scoped(supabase.table("execution_history").update({"execution_result": execution_result}), user_id)
        .eq("id", execution_id)
        .execute()
    )

    return response.data[0] if response.data else None
