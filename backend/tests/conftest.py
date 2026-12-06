import pytest

from backend import workspace as workspace_module


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    """An isolated workspace: no saved setting, COPYCAT_WORKSPACE -> tmp dir."""

    ws = tmp_path / "ws"
    ws.mkdir()
    monkeypatch.setattr(workspace_module, "_SETTINGS_FILE", tmp_path / "settings.json")
    monkeypatch.setenv("COPYCAT_WORKSPACE", str(ws))
    return ws.resolve()
