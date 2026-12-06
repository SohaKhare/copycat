import json
from pathlib import Path

import pytest

from backend import workspace as w


def test_default_when_nothing_configured(tmp_path, monkeypatch):
    monkeypatch.setattr(w, "_SETTINGS_FILE", tmp_path / "settings.json")
    monkeypatch.setenv("COPYCAT_WORKSPACE", "")
    assert w.get_workspace() == w.DEFAULT_WORKSPACE.resolve()


def test_env_var_is_used(workspace):
    assert w.get_workspace() == workspace


def test_saved_setting_overrides_env(workspace, tmp_path):
    chosen = tmp_path / "chosen"
    w.set_workspace(str(chosen))
    assert w.get_workspace() == chosen.resolve()


def test_set_creates_folder_and_persists(workspace, tmp_path):
    chosen = tmp_path / "a" / "b"
    result = w.set_workspace(str(chosen))
    assert result == chosen.resolve() and chosen.is_dir()
    assert json.loads((tmp_path / "settings.json").read_text())["workspace"] == str(result)


def test_set_strips_quotes_and_whitespace(workspace, tmp_path):
    chosen = tmp_path / "quoted"
    assert w.set_workspace(f'  "{chosen}"  ') == chosen.resolve()


def test_corrupt_settings_file_is_ignored(workspace, tmp_path):
    (tmp_path / "settings.json").write_text("{not json")
    assert w.get_workspace() == workspace


@pytest.mark.parametrize("bad", ["", "   ", "relative/path", "./here"])
def test_rejects_empty_or_relative(workspace, bad):
    with pytest.raises(w.WorkspaceError):
        w.set_workspace(bad)


def test_rejects_filesystem_root(workspace):
    with pytest.raises(w.WorkspaceError):
        w.set_workspace(Path(Path.home().anchor).as_posix())


def test_rejects_home_and_its_parents(workspace):
    with pytest.raises(w.WorkspaceError):
        w.set_workspace(str(Path.home()))
    with pytest.raises(w.WorkspaceError):
        w.set_workspace(str(Path.home().parent))


def test_rejects_existing_file(workspace, tmp_path):
    f = tmp_path / "file.txt"
    f.write_text("x")
    with pytest.raises(w.WorkspaceError):
        w.set_workspace(str(f))


def test_rejected_value_is_not_saved(workspace, tmp_path):
    with pytest.raises(w.WorkspaceError):
        w.set_workspace("relative")
    assert not (tmp_path / "settings.json").exists()
    assert w.get_workspace() == workspace
