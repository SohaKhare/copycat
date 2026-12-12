"""The turn guard catches a live model that talks instead of calling a tool."""

from backend.voice.turn_guard import TurnGuard, claims_action


class Conf:
    def __init__(self, waiting=False):
        self.waiting = waiting


def guard(waiting=False):
    conf = Conf(waiting)
    return TurnGuard(conf), conf


def test_nothing_said_means_nothing_to_do():
    g, _ = guard(waiting=True)
    assert g.decide("Sure, I'll do that.") is None


def test_clear_yes_to_a_waiting_plan_is_approved():
    g, _ = guard(waiting=True)
    g.heard("Ye")
    g.heard("s go ahead.")
    d = g.decide("Got it, running it now.")
    assert d.kind == "approve"


def test_no_to_a_waiting_plan_is_cancelled():
    g, _ = guard(waiting=True)
    g.heard("No.")
    assert g.decide("").kind == "cancel"


def test_a_hedged_yes_cancels_rather_than_runs():
    g, _ = guard(waiting=True)
    g.heard("Yes but wait")
    assert g.decide("").kind == "cancel"


def test_an_unclear_answer_is_left_for_the_model_to_clarify():
    g, _ = guard(waiting=True)
    g.heard("Hmm, what does that do?")
    assert g.decide("Let me explain.") is None


def test_a_claim_with_no_tool_call_is_nudged_once():
    g, _ = guard()
    g.heard("Make a voice test folder.")
    first = g.decide("Sure, I'll make that folder for you.")
    assert first.kind == "nudge"
    assert first.utterance == "Make a voice test folder."
    assert g.decide("Sure, I'll make that folder for you.") is None


def test_chat_without_a_claim_is_not_nudged():
    g, _ = guard()
    g.heard("Hello, can you hear me?")
    assert g.decide("Yes, I can hear you. How can I help?") is None


def test_a_tool_call_clears_what_was_said():
    g, _ = guard()
    g.heard("Make a voice test folder.")
    g.tool_called()
    assert g.decide("Sure, I'll make that folder for you.") is None


def test_a_new_request_can_be_nudged_after_a_tool_call():
    g, _ = guard()
    g.heard("First thing.")
    assert g.decide("I'll do it now.").kind == "nudge"
    g.tool_called()
    g.heard("Second thing.")
    assert g.decide("Working on it.").kind == "nudge"


def test_claim_detection():
    assert claims_action("Sure, I’ll give that another try.")
    assert claims_action("Got it, running it now.")
    assert claims_action("On it!")
    assert not claims_action("I can hear you loud and clear.")
    assert not claims_action("Okay, I've cancelled that.")
