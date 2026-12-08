"""Chat persistence, always scoped to one user.

Same convention as storage/skills.py: ``user_id`` is a required keyword-only
argument; ``None`` means auth is disabled (single-user mode, no scoping).
"""

from datetime import datetime, timezone

from backend.database.supabase import supabase

DEFAULT_TITLE = "New chat"


def _scoped(query, user_id: str | None):
    return query.eq("user_id", user_id) if user_id else query


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def create_chat(*, user_id: str | None, title: str = DEFAULT_TITLE) -> dict:
    data = {"title": title}
    if user_id:
        data["user_id"] = user_id
    response = supabase.table("chats").insert(data).execute()
    return response.data[0]


def list_chats(*, user_id: str | None) -> list[dict]:
    response = (
        _scoped(supabase.table("chats").select("*"), user_id)
        .order("updated_at", desc=True)
        .execute()
    )
    return response.data


def get_chat(chat_id: str, *, user_id: str | None) -> dict | None:
    response = (
        _scoped(supabase.table("chats").select("*"), user_id)
        .eq("id", chat_id)
        .execute()
    )
    return response.data[0] if response.data else None


def update_chat(chat_id: str, data: dict, *, user_id: str | None) -> dict | None:
    response = (
        _scoped(supabase.table("chats").update({**data, "updated_at": _now()}), user_id)
        .eq("id", chat_id)
        .execute()
    )
    return response.data[0] if response.data else None


def delete_chat(chat_id: str, *, user_id: str | None) -> bool:
    response = (
        _scoped(supabase.table("chats").delete(), user_id)
        .eq("id", chat_id)
        .execute()
    )
    return len(response.data) > 0


def list_messages(chat_id: str, *, user_id: str | None) -> list[dict]:
    """All messages of a chat, oldest first."""

    response = (
        _scoped(supabase.table("chat_messages").select("*"), user_id)
        .eq("chat_id", chat_id)
        .order("created_at", desc=False)
        .execute()
    )
    return response.data


def add_message(
    chat_id: str,
    *,
    role: str,
    content: str,
    user_id: str | None,
    modality: str = "text",
    speakable: str | None = None,
    resolved_skill_ids: list[str] | None = None,
    meta: dict | None = None,
) -> dict:
    data = {
        "chat_id": chat_id,
        "role": role,
        "content": content,
        "modality": modality,
        "speakable": speakable,
        "resolved_skill_ids": resolved_skill_ids or [],
        "meta": meta or {},
    }
    if user_id:
        data["user_id"] = user_id
    response = supabase.table("chat_messages").insert(data).execute()
    return response.data[0]
