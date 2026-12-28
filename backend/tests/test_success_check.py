"""Browser runs are judged against what "done" means."""

import json
from types import SimpleNamespace

import pytest

from backend.ai import success_check
from backend.ai.success_check import EMPTY_REPLY, check_run, clean_criteria
from backend.executors import browser
from backend.models.execution import ExecutionPlan


def _judge(monkeypatch, answer):
    prompts = []

    def fake(*, model, contents, config=None):
        prompts.append(contents)
        if isinstance(answer, Exception):
            raise answer
        return SimpleNamespace(text=answer if isinstance(answer, str) else json.dumps(answer))

    monkeypatch.setattr(success_check, "call_gemini", fake)
    return prompts


def test_criteria_are_cleaned_and_capped():
    assert clean_criteria(None) == [] and clean_criteria("x") == []
    assert clean_criteria([" a ", "", "b"]) == ["a", "b"]
    assert len(clean_criteria(list("abcdefgh"))) == 5


@pytest.mark.parametrize("reply", ["", "   ", EMPTY_REPLY])
def test_no_result_is_unmet_without_asking_a_model(monkeypatch, reply):
    prompts = _judge(monkeypatch, {"met": True})
    assert check_run("goal", [], reply).met is False and not prompts


def test_criteria_reach_the_judge(monkeypatch):
    prompts = _judge(monkeypatch, {"met": True, "reason": "ok"})
    assert check_run("goal", ["Lists each email"], "1. hello").met is True
    assert "Lists each email" in prompts[0]


@pytest.mark.parametrize("answer", ["not json", {"met": "yes"}, RuntimeError("quota")])
def test_a_broken_checker_is_unknown(monkeypatch, answer):
    _judge(monkeypatch, answer)
    assert check_run("goal", [], "reply").met is None


def _run(monkeypatch, verdict):
    _judge(monkeypatch, verdict)
    session = browser.BrowserExecutionSession()
    monkeypatch.setattr(session, "_run_goal", lambda goal, **kw: "Please sign in.")
    plan = ExecutionPlan(skill_id="1", skill_name="s", environment="browser", goal="g",
                         parameters=[], steps=[], success_criteria=["Lists emails"])
    return session.execute_plan(plan)


def test_unmet_run_is_reported_as_failed_and_keeps_the_reply(monkeypatch):
    result = _run(monkeypatch, {"met": False, "reason": "Hit a sign-in wall."})
    assert result.success is False
    assert "sign-in wall" in result.message and "Please sign in." in result.message


def test_unknown_verdict_does_not_fail_the_run(monkeypatch):
    assert _run(monkeypatch, "garbage").success is True
