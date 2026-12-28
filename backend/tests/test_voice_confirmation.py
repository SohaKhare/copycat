"""Voice: file changes are read out and need a clear spoken yes."""

import types

import pytest

from backend import pending_runs
from backend.models.execution import ExecutionPlan, ExecutionPlanStep
from backend.voice.confirmation import VoiceConfirmation, is_clear_yes, spoken_plan


@pytest.mark.parametrize(
    "text",
    ["yes", "Yes!", "yeah go ahead", "okay", "OK, do it", "sure", "yep please do", "Run it.", "sounds good"],
)
def test_clear_yes(text):
    assert is_clear_yes(text)


@pytest.mark.parametrize(
    "text",
    ["", "no", "nope", "yes but wait", "okay no", "don't", "do not do it", "cancel that",
     "hold on", "actually, stop", "yes... actually no", "maybe", "what does it do", "I know"],
)
def test_anything_unclear_or_negative_is_not_a_yes(text):
    assert not is_clear_yes(text)


def test_words_that_merely_contain_yes_or_ok_do_not_count():
    assert not is_clear_yes("yesterday")
    assert not is_clear_yes("token")


# --- what is read aloud -------------------------------------------------------


def described(steps, warnings=(), name="Sort"):
    return {
        "skill_name": name,
        "steps": [
            {"step_number": i, "action": a, "description": d, "changes": c}
            for i, (a, d, c) in enumerate(steps, 1)
        ],
        "warnings": [{"step_number": n, "message": m} for n, m in warnings],
    }


def test_spoken_plan_names_changes_warnings_and_asks():
    text = spoken_plan([described(
        [("find_file", "Look for old.pdf", False), ("delete_to_trash", "Delete old.pdf", True)],
        warnings=[(2, "old.pdf doesn't exist yet.")],
    )])
    assert "Delete old.pdf (it goes to the trash, so it can be recovered)" in text
    assert "Look for old.pdf" not in text  # read-only steps are not spoken
    assert "Heads up, step 2: old.pdf doesn't exist yet." in text
    assert text.endswith("Say yes to run it, or no to cancel.")


def test_spoken_plan_is_short_for_long_plans():
    steps = [("move_file", f"Move file {i}", True) for i in range(1, 9)]
    text = spoken_plan([described(steps)])
    assert "Move file 5" in text and "Move file 6" not in text and "and 3 more steps" in text


# --- the confirmation flow ----------------------------------------------------


@pytest.fixture(autouse=True)
def _clean():
    pending_runs.clear()
    yield
    pending_runs.clear()


def outcome():
    plan = ExecutionPlan(
        skill_id="s", skill_name="Sort", environment="macos", goal="g", parameters=[],
        steps=[ExecutionPlanStep(step_number=1, action="create_folder", description="Create Out",
                                 parameters={"folder_path": "Out"})],
    )
    return types.SimpleNamespace(resolution="R", planned=["P"], plans=[plan])


@pytest.fixture
def vc(workspace):
    calls = []

    def runner(**kw):
        calls.append(kw)
        return types.SimpleNamespace(reply=types.SimpleNamespace(speakable="Done, made Out.", text="t"))

    v = VoiceConfirmation("u1", runner)
    v.calls = calls
    return v


def test_propose_reads_the_plan_and_holds_it(vc):
    spoken = vc.propose("make a folder", outcome())
    assert "Create Out" in spoken and vc.waiting and vc.calls == []


def test_a_model_saying_yes_is_not_enough(vc):
    vc.propose("make a folder", outcome())
    reply = vc.resolve(approve=True)
    assert "haven't heard a clear yes" in reply
    assert vc.calls == [] and vc.waiting  # still waiting for the real answer


def test_a_spoken_yes_runs_exactly_the_held_plan_once(vc):
    vc.propose("make a folder", outcome())
    vc.hear("yes please go ahead")
    assert vc.resolve(approve=True) == "Done, made Out."
    [call] = vc.calls
    assert call["command"] == "make a folder" and call["planned"] == ["P"] and call["modality"] == "voice"
    assert call["user_id"] == "u1"
    assert not vc.waiting
    assert "nothing waiting" in vc.resolve(approve=True)
    assert len(vc.calls) == 1


def test_a_hesitant_answer_does_not_run_it(vc):
    vc.propose("make a folder", outcome())
    vc.hear("yes but wait")
    assert "haven't heard a clear yes" in vc.resolve(approve=True)
    assert vc.calls == []


def test_speech_before_the_plan_is_announced_does_not_count(vc):
    vc.hear("yes")  # nothing waiting yet, so it is not recorded
    vc.propose("make a folder", outcome())
    assert "haven't heard a clear yes" in vc.resolve(approve=True)
    assert vc.calls == []


def test_a_new_plan_clears_earlier_answers(vc):
    vc.propose("first", outcome())
    vc.hear("yes")
    vc.propose("second", outcome())
    assert "haven't heard a clear yes" in vc.resolve(approve=True)
    assert vc.calls == []


def test_declining_cancels_without_needing_a_transcript(vc):
    vc.propose("make a folder", outcome())
    assert "cancelled" in vc.resolve(approve=False)
    assert vc.calls == [] and not vc.waiting
    assert "nothing waiting" in vc.resolve(approve=True)


def test_replacing_a_plan_discards_the_old_one(vc):
    vc.propose("first", outcome())
    first = next(iter(pending_runs._pending))
    vc.propose("second", outcome())
    assert first not in pending_runs._pending and len(pending_runs._pending) == 1


def test_an_expired_plan_is_not_run(vc):
    vc.propose("make a folder", outcome())
    for held in pending_runs._pending.values():
        held.created -= pending_runs.TTL_SECONDS + 1
    vc.hear("yes")
    assert "expired" in vc.resolve(approve=True)
    assert vc.calls == []


def test_another_users_session_cannot_claim_the_plan(workspace):
    a = VoiceConfirmation("alice", lambda **kw: None)
    b = VoiceConfirmation("bob", lambda **kw: None)
    a.propose("x", outcome())
    b._token, b._heard = a._token, ["yes"]  # bob somehow learns alice's token
    assert "expired" in b.resolve(approve=True)
    assert a.waiting


# --- the live session's tool wiring (no microphone needed) --------------------


@pytest.fixture
def live(monkeypatch, workspace):
    import asyncio
    import sys

    fake = types.ModuleType("pyaudio")
    fake.paInt16 = 8
    fake.PyAudio = lambda: object()
    monkeypatch.setitem(sys.modules, "pyaudio", fake)
    db = types.ModuleType("backend.database.supabase")
    db.supabase = object()
    monkeypatch.setitem(sys.modules, "backend.database.supabase", db)
    for name in ("backend.storage.skills", "backend.storage.execution_history",
                 "backend.voice.command_bridge", "backend.ai.orchestrator",
                 "backend.voice.live_agent"):
        monkeypatch.delitem(sys.modules, name, raising=False)

    import backend.voice.live_agent as agent
    from backend.voice.command_bridge import PreviewOutcome

    sent, ran = [], []

    class FakeSession:
        async def send_tool_response(self, function_responses):
            sent.extend(function_responses)

    def finished(text):
        return types.SimpleNamespace(reply=types.SimpleNamespace(speakable=text, text=text))

    state = types.SimpleNamespace(changing=True)

    def fake_preview(command, modality, user_id, context=""):
        if state.changing:
            return PreviewOutcome(resolution="R", planned=["P"], plans=outcome().plans)
        return finished("Looked, nothing to change.")

    def fake_run_planned(**kw):
        ran.append(kw)
        return finished("Done, made Out.")

    monkeypatch.setattr(agent, "preview_command", fake_preview)
    session = agent.VoiceSession(user_id="u1")
    session.confirmation._run_planned = fake_run_planned
    session.session = FakeSession()

    def call(name, **args):
        tool_call = types.SimpleNamespace(
            function_calls=[types.SimpleNamespace(id="1", name=name, args=args)]
        )
        asyncio.run(session.handle_tool_call(tool_call))
        return sent[-1].response

    yield types.SimpleNamespace(session=session, call=call, sent=sent, ran=ran, state=state, agent=agent)
    sys.modules.pop("backend.voice.live_agent", None)


def test_the_model_is_given_the_confirmation_tool(live):
    names = [d.name for d in live.agent.CONFIG.tools[0].function_declarations]
    assert names == ["run_command", "confirm_pending_run"]


def test_run_command_for_a_file_change_waits_instead_of_running(live):
    response = live.call("run_command", command="make a folder")
    assert response["awaiting_confirmation"] is True and "Say yes to run it" in response["result"]
    assert live.ran == []


def test_full_voice_flow_needs_the_users_real_yes(live):
    live.call("run_command", command="make a folder")

    # The model tries to approve before the user answered: refused.
    refused = live.call("confirm_pending_run", approve=True)
    assert "haven't heard a clear yes" in refused["result"] and live.ran == []

    live.session.confirmation.hear("yes do it")  # what receive_from_model feeds in
    done = live.call("confirm_pending_run", approve=True)
    assert done["result"] == "Done, made Out." and len(live.ran) == 1


def test_read_only_commands_still_run_straight_away(live):
    live.state.changing = False
    response = live.call("run_command", command="what is in Downloads")
    assert response == {"result": "Looked, nothing to change."}
    assert not live.session.confirmation.waiting


def test_saying_no_cancels_and_runs_nothing(live):
    live.call("run_command", command="make a folder")
    assert "cancelled" in live.call("confirm_pending_run", approve=False)["result"]
    assert live.ran == []


def test_spoken_plan_for_a_browser_run_names_sites_and_notes():
    from backend.voice.confirmation import spoken_plan

    text = spoken_plan([{
        "skill_name": "Summarise emails", "steps": [], "warnings": [],
        "sites": ["mail.google.com", "chatgpt.com"],
        "notes": ["Moves content between mail.google.com and chatgpt.com: what it reads on one site goes to the other."],
    }])
    assert "mail.google.com, chatgpt.com" in text and "Heads up" in text and text.endswith("cancel.")
