import json
import types

import pytest

from backend.ai import chat_memory as cm


def _msgs(n, start=0):
    return [
        {"role": "user" if (start + i) % 2 == 0 else "assistant", "content": f"m{start + i}"}
        for i in range(n)
    ]


# --- titles ----------------------------------------------------------------


def test_title_short_text_is_kept():
    assert cm.make_title("  open   my notes ") == "open my notes"


def test_title_is_truncated_with_ellipsis():
    title = cm.make_title("x" * 200)
    assert len(title) == cm.TITLE_CHARS and title.endswith("…")


def test_title_of_empty_text_is_default():
    assert cm.make_title("   ") == "New chat"


# --- context ---------------------------------------------------------------


def test_empty_context_is_empty_string():
    assert cm.build_context(summary=None, facts=[], messages=[], summarized_count=0) == ""


def test_context_has_facts_summary_and_messages():
    text = cm.build_context(
        summary="User organises PDFs.",
        facts=[{"id": "1", "text": "Name is Priya"}],
        messages=[{"role": "user", "content": "hi"}, {"role": "assistant", "content": "done"}],
        summarized_count=0,
    )
    assert "- Name is Priya" in text
    assert "User organises PDFs." in text
    assert "User: hi" in text and "CopyCat: done" in text


def test_context_skips_messages_already_summarized():
    text = cm.build_context(
        summary="s", facts=[], messages=_msgs(5), summarized_count=3
    )
    assert "m0" not in text and "m2" not in text
    assert "m3" in text and "m4" in text


def test_long_messages_are_clipped():
    text = cm.build_context(
        summary=None, facts=[], messages=[{"role": "user", "content": "y" * 5000}], summarized_count=0
    )
    assert len(text) < cm.MAX_MESSAGE_CHARS + 100


# --- compaction window -----------------------------------------------------


def test_no_compaction_inside_the_window():
    assert cm.messages_to_compact(_msgs(cm.WINDOW + cm.COMPACT_BATCH - 1), 0) == []


def test_compaction_folds_everything_older_than_the_window():
    messages = _msgs(cm.WINDOW + cm.COMPACT_BATCH)
    older = cm.messages_to_compact(messages, 0)
    assert [m["content"] for m in older] == [f"m{i}" for i in range(cm.COMPACT_BATCH)]


def test_compaction_skips_what_the_summary_covers():
    messages = _msgs(cm.WINDOW + 2 * cm.COMPACT_BATCH)
    older = cm.messages_to_compact(messages, cm.COMPACT_BATCH)
    assert [m["content"] for m in older][0] == f"m{cm.COMPACT_BATCH}"
    assert len(older) == cm.COMPACT_BATCH
    # Once the summary covers all of them, nothing is left to fold.
    assert cm.messages_to_compact(messages, 2 * cm.COMPACT_BATCH) == []


def test_compaction_waits_for_a_full_batch_beyond_the_summary():
    messages = _msgs(cm.WINDOW + cm.COMPACT_BATCH + 3)
    assert cm.messages_to_compact(messages, cm.COMPACT_BATCH) == []


def test_twelfth_message_still_has_context():
    """After 12 messages nothing is lost: all are still in the prompt, verbatim."""

    text = cm.build_context(summary=None, facts=[], messages=_msgs(12), summarized_count=0)
    assert all(f"m{i}" in text for i in range(12))


# --- facts -----------------------------------------------------------------


@pytest.mark.parametrize(
    "secret",
    [
        "Password is hunter2",
        "API key sk-123",
        "Card number 4111 1111 1111 1111",
        "SSN 123-45-6789",
        "Their token is abc",
        "PIN is 4321",
    ],
)
def test_secret_like_facts_are_dropped(secret):
    assert cm.clean_facts([secret, "Prefers dark mode"]) == ["Prefers dark mode"]


def test_clean_facts_validates_and_dedupes():
    raw = ["  Name is  Priya ", "name is priya", "", 5, None, "x" * 500]
    assert cm.clean_facts(raw) == ["Name is Priya"]


def test_clean_facts_rejects_non_lists():
    assert cm.clean_facts("nope") == [] and cm.clean_facts(None) == []


def test_merge_facts_dedupes_and_caps():
    existing = [{"id": "a", "text": "Likes PDFs"}]
    merged = cm.merge_facts(existing, ["likes pdfs", "Name is Priya"])
    assert [f["text"] for f in merged] == ["Likes PDFs", "Name is Priya"]
    assert all(f["id"] for f in merged)

    many = cm.merge_facts([], [f"fact {i}" for i in range(cm.MAX_FACTS + 5)])
    assert len(many) == cm.MAX_FACTS and many[-1]["text"] == f"fact {cm.MAX_FACTS + 4}"


# --- compact_chat ----------------------------------------------------------


@pytest.fixture
def stores(monkeypatch):
    """Fake storage + model so compact_chat runs without Supabase or an LLM."""

    state = types.SimpleNamespace(facts=[], updates=[], reply="", calls=[])

    chats = types.ModuleType("backend.storage.chats")
    chats.update_chat = lambda chat_id, data, user_id: state.updates.append((chat_id, data, user_id))
    profile = types.ModuleType("backend.storage.profile")
    profile.get_facts = lambda user_id: list(state.facts)
    profile.save_facts = lambda facts, user_id: setattr(state, "facts", facts)
    client = types.ModuleType("backend.ai.gemini_client")

    def call_gemini(model, contents, config=None):
        state.calls.append(contents)
        if isinstance(state.reply, Exception):
            raise state.reply
        return types.SimpleNamespace(text=state.reply)

    client.call_gemini = call_gemini
    import sys

    for name, module in (
        ("backend.storage.chats", chats),
        ("backend.storage.profile", profile),
        ("backend.ai.gemini_client", client),
    ):
        monkeypatch.setitem(sys.modules, name, module)
    return state


def _chat(summarized=0):
    return {"id": "c1", "compacted_summary": None, "summarized_count": summarized}


def test_compact_updates_summary_count_and_facts(stores):
    stores.reply = json.dumps({"summary": "  They sort PDFs. ", "facts": ["Name is Priya", "password is x"]})
    messages = _msgs(cm.WINDOW + cm.COMPACT_BATCH)

    assert cm.compact_chat(_chat(), messages, user_id="u1") is True

    assert stores.updates == [
        ("c1", {"compacted_summary": "They sort PDFs.", "summarized_count": cm.COMPACT_BATCH}, "u1")
    ]
    assert [f["text"] for f in stores.facts] == ["Name is Priya"]  # secret dropped


def test_compact_accepts_fenced_json(stores):
    stores.reply = '```json\n{"summary": "ok", "facts": []}\n```'
    assert cm.compact_chat(_chat(), _msgs(cm.WINDOW + cm.COMPACT_BATCH), user_id=None)


def test_compact_does_nothing_when_not_needed(stores):
    assert cm.compact_chat(_chat(), _msgs(5), user_id="u1") is False
    assert stores.calls == []


def test_compact_never_raises_and_changes_nothing_on_failure(stores):
    stores.reply = RuntimeError("model down")
    assert cm.compact_chat(_chat(), _msgs(cm.WINDOW + cm.COMPACT_BATCH), user_id="u1") is False
    assert stores.updates == []


def test_compact_rejects_a_reply_without_summary(stores):
    stores.reply = json.dumps({"facts": ["x"]})
    assert cm.compact_chat(_chat(), _msgs(cm.WINDOW + cm.COMPACT_BATCH), user_id="u1") is False
    assert stores.updates == [] and stores.facts == []
