import pytest

from backend.ai import environment as env


@pytest.fixture
def on(monkeypatch):
    def _set(name):
        monkeypatch.setattr(env, "get_current_environment", lambda: name)

    return _set


def test_macos_prompt_offers_macos_not_windows(on):
    on("macos")
    schema, text = env.environment_choices()
    assert schema == "browser | macos"
    assert '"macos"' in text and "windows" not in text.lower()


def test_windows_prompt_offers_windows(on):
    on("windows")
    schema, text = env.environment_choices()
    assert schema == "browser | windows"
    assert '"windows"' in text and "macos" not in text.lower()


def test_linux_prompt_is_browser_only(on):
    on("linux")
    schema, text = env.environment_choices()
    assert schema == "browser"
    assert "macos" not in text and "windows" not in text.lower()


@pytest.mark.parametrize("raw", ["windows", "Windows", "macos", "mac", "darwin", "desktop"])
def test_os_values_map_to_this_machine(on, raw):
    on("macos")
    out = env.normalize_environment({"candidate_skills": [{"environment": raw}]})
    assert out["candidate_skills"][0]["environment"] == "macos"


def test_browser_is_preserved_and_case_folded(on):
    on("macos")
    out = env.normalize_environment({"candidate_skills": [{"environment": " Browser "}]})
    assert out["candidate_skills"][0]["environment"] == "browser"


def test_os_skill_on_unsupported_machine_becomes_browser(on):
    on("linux")
    out = env.normalize_environment({"candidate_skills": [{"environment": "windows"}]})
    assert out["candidate_skills"][0]["environment"] == "browser"


def test_missing_environment_defaults_to_browser(on):
    on("windows")
    out = env.normalize_environment({"candidate_skills": [{}]})
    assert out["candidate_skills"][0]["environment"] == "browser"


def test_no_skills_is_fine(on):
    on("windows")
    assert env.normalize_environment({}) == {}
