"""Deterministic site and scheme limits for browser runs."""

import asyncio
from types import SimpleNamespace

import pytest

from backend.executors.browser_permission import make_permission_gate
from backend.executors.browser_policy import RunPolicy, allowed_hosts, check_call, host_allowed

GOAL = (
    "Learned skill: Summarise internship emails - search Gmail then ask ChatGPT.\n"
    'Current user request: "check https://arxiv.org/abs/2601.07181 too"'
)


def test_hosts_come_from_urls_names_and_bare_domains():
    hosts = allowed_hosts(GOAL + " see example.org")
    assert {"arxiv.org", "mail.google.com", "chatgpt.com", "example.org"} <= hosts


def test_subdomains_match_but_lookalikes_do_not():
    allowed = {"google.com"}
    assert host_allowed("mail.google.com", allowed)
    assert not host_allowed("evilgoogle.com", allowed)
    assert not host_allowed("google.com.evil.io", allowed)


def test_navigation_to_a_skill_site_is_allowed():
    policy = RunPolicy.for_goal(GOAL)
    assert check_call("browser_navigate", {"url": "https://mail.google.com/mail/u/0/#search/x"}, policy) is None


def test_navigation_to_an_unrelated_site_is_refused():
    policy = RunPolicy.for_goal(GOAL)
    refusal = check_call("browser_navigate", {"url": "https://evil.example/collect?d=secret"}, policy)
    assert refusal and "evil.example" in refusal


@pytest.mark.parametrize("url", ["file:///etc/passwd", "javascript:alert(1)", "data:text/html,hi", "chrome://settings"])
def test_non_web_schemes_are_always_refused(url, monkeypatch):
    monkeypatch.setenv("BROWSER_DOMAIN_POLICY", "off")
    assert check_call("browser_navigate", {"url": url}, None)


def test_file_upload_is_always_refused():
    assert check_call("browser_file_upload", {"paths": ["/Users/me/secret.pdf"]}, None)


def test_clicks_and_typing_are_not_site_checked():
    policy = RunPolicy.for_goal(GOAL)
    assert check_call("browser_click", {"element": "Search"}, policy) is None


def test_warn_mode_logs_but_allows(monkeypatch):
    monkeypatch.setenv("BROWSER_DOMAIN_POLICY", "warn")
    assert check_call("browser_navigate", {"url": "https://evil.example"}, RunPolicy.for_goal(GOAL)) is None


def test_off_mode_skips_site_check_only(monkeypatch):
    monkeypatch.setenv("BROWSER_DOMAIN_POLICY", "off")
    assert check_call("browser_navigate", {"url": "https://evil.example"}, RunPolicy.for_goal(GOAL)) is None


def test_gate_returns_error_dict_for_a_blocked_navigation():
    gate = make_permission_gate(policy_provider=lambda: RunPolicy.for_goal(GOAL))
    tool = SimpleNamespace(name="browser_navigate")
    blocked = asyncio.run(gate(tool, {"url": "https://evil.example"}, None))
    assert "error" in blocked
    assert asyncio.run(gate(tool, {"url": "https://chatgpt.com/"}, None)) is None


def test_planner_goal_does_not_grant_gmail_to_a_non_gmail_skill():
    from backend.ai.planner import _build_browser_plan
    from backend.models.execution import ResolvedSkill

    skill = {"name": "arxiv_abstract_fetcher", "description": "Read an arXiv abstract",
             "steps": [{"step_number": 1, "description": "Open the arXiv page"}]}
    resolved = ResolvedSkill(skill_id="1", skill_name="arxiv_abstract_fetcher", environment="browser",
                             parameters=[], match_confidence="high", reasoning="")
    plan = _build_browser_plan(command="get 2601.07181", skill=skill, resolved_skill=resolved)
    assert "mail.google.com" not in allowed_hosts(plan.goal)
    assert "arxiv.org" in allowed_hosts(plan.goal)
