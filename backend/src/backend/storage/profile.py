"""What CopyCat remembers about a user ("facts"), always scoped to one user.

One row per user holding a JSON list of ``{id, text, created_at}``. With auth
disabled (``user_id=None``) a single shared row with a null ``user_id`` is used.
"""

from datetime import datetime, timezone

from backend.database.supabase import supabase


def _row_query(user_id: str | None):
    query = supabase.table("user_profiles").select("*")
    return query.eq("user_id", user_id) if user_id else query.is_("user_id", "null")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_facts(*, user_id: str | None) -> list[dict]:
    response = _row_query(user_id).limit(1).execute()
    if not response.data:
        return []
    facts = response.data[0].get("facts")
    return facts if isinstance(facts, list) else []


def save_facts(facts: list[dict], *, user_id: str | None) -> list[dict]:
    """Replace the stored facts (creating the row if needed)."""

    existing = _row_query(user_id).limit(1).execute()
    payload = {"facts": facts, "updated_at": _now()}
    if existing.data:
        supabase.table("user_profiles").update(payload).eq(
            "id", existing.data[0]["id"]
        ).execute()
    else:
        row = {**payload}
        if user_id:
            row["user_id"] = user_id
        supabase.table("user_profiles").insert(row).execute()
    return facts


def clear_facts(*, user_id: str | None) -> None:
    save_facts([], user_id=user_id)
