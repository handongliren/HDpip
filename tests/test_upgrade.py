import subprocess
from unittest.mock import Mock

import HDpip

def test_invalid_state_is_ignored(tmp_path, ):
    upgrade = HDpip.gui.upgrade
    manager = HDpip.core.data.DataManager()
    manager.custom_setting = tmp_path / "setting.json"

    for target, attempts in (("invalid", 0), ("1.0", 0), ("2.0", -1), ("2.0", True)):
        upgrade._writeState({"from_version": "1.0", "to_version": target, "attempts": attempts}, manager)
        assert upgrade._readState(manager) is None

def test_updater_launch_failure_counts_as_attempt(tmp_path, monkeypatch, ):
    upgrade = HDpip.gui.upgrade
    manager = HDpip.core.data.DataManager()
    manager.custom_setting = tmp_path / "setting.json"
    upgrade._writeState({"from_version": "1.0", "to_version": "2.0", "attempts": 0}, manager)
    script = tmp_path / "copy" / "HDpip" / "gui" / "upgrade.py"
    script.parent.mkdir(parents = True)
    script.touch()

    fail_to_launch = Mock(side_effect = OSError("Failed to launch updater"))
    monkeypatch.setattr(subprocess, "Popen", fail_to_launch)
    assert not upgrade.launchUpdater(True, manager)
    assert upgrade._readState(manager)["attempts"] == 1
    assert "Failed to launch updater" in (tmp_path / "copy" / "error.log").read_text(encoding = "utf-8")
