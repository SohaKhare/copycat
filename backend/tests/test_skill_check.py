"""Teach-time check of file skills against the verbs CopyCat can run."""

import json
from types import SimpleNamespace

from backend.ai import skill_check
from backend.ai.skill_check import VERB_PARAMS, repair_skills, skill_problems
from backend.executors.fileops import NEW_VERBS
from backend.models.learning import CandidateSkill, CandidateSkillStep


def _skill(steps, environment="macos"):
    return CandidateSkill(
        name="Sort PDFs",
        description="d",
        environment=environment,
        confidence="high",
        steps=[CandidateSkillStep(step_number=i + 1, **s) for i, s in enumerate(steps)],
    )


GOOD = {
    "action": "move_matching_files",
    "description": "move pdfs",
    "observed_data": {"source_folder": "Downloads", "pattern": "*.pdf", "destination_folder": "Study"},
}
BAD = {"action": "identify_pdf_files", "description": "Identify all PDFs", "observed_data": {}}


def _fake_gemini(monkeypatch, answer):
    calls = []

    def fake(*, model, contents, config=None):
        calls.append(contents)
        return SimpleNamespace(text=answer if isinstance(answer, str) else json.dumps(answer))

    monkeypatch.setattr(skill_check, "call_gemini", fake)
    return calls


def test_every_new_verb_has_a_parameter_table_entry():
    assert set(NEW_VERBS) <= set(VERB_PARAMS)


def test_good_skill_has_no_problems_and_no_model_call(monkeypatch):
    calls = _fake_gemini(monkeypatch, [])
    assert repair_skills([_skill([GOOD])]) == []
    assert calls == []


def test_browser_skills_are_never_checked(monkeypatch):
    calls = _fake_gemini(monkeypatch, [])
    assert repair_skills([_skill([BAD], environment="browser")]) == []
    assert calls == []


def test_unknown_action_and_missing_params_are_flagged():
    bad = {"action": "move_file", "description": "x", "observed_data": {"source_path": "a.pdf"}}
    problems = skill_problems(_skill([BAD, bad]))
    assert [p["step_number"] for p in problems] == [1, 2]
    assert "destination_folder" in problems[1]["message"]


def test_pattern_given_to_a_single_file_verb_is_flagged():
    step = {"action": "find_file", "description": "x", "observed_data": {"file_path": "Downloads/*.pdf"}}
    assert "move_matching_files" in skill_problems(_skill([step]))[0]["message"]


def test_one_repair_fixes_the_skill(monkeypatch):
    calls = _fake_gemini(monkeypatch, [{"step_number": 1, **GOOD}])
    skill = _skill([BAD])
    assert repair_skills([skill]) == []
    assert skill.steps[0].action == "move_matching_files"
    assert len(calls) == 1


def test_failed_repair_becomes_a_warning_and_keeps_original(monkeypatch):
    calls = _fake_gemini(monkeypatch, [{"step_number": 1, **BAD}])
    skill = _skill([BAD])
    warnings = repair_skills([skill])
    assert len(calls) == 1  # one attempt, never a loop
    assert warnings[0]["skill_name"] == "Sort PDFs" and warnings[0]["step_number"] == 1
    assert skill.steps[0].action == "identify_pdf_files"


def test_garbage_repair_answer_never_raises(monkeypatch):
    _fake_gemini(monkeypatch, "not json at all")
    warnings = repair_skills([_skill([BAD])])
    assert len(warnings) == 1
