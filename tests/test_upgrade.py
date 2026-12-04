import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, call, patch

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


class UpgradeTestCase(unittest.TestCase):
    def setUp(self, ):
        temp_dir = TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        self.upgrade = HDpip.gui.upgrade
        self.version = HDpip.core.util.Version
        self.manager = Mock(custom_setting = Path(temp_dir.name).resolve() / "setting.json")
        self.copy_root = self.manager.custom_setting.parent / "copy"
        self.state_path = self.copy_root / "state.json"
        self.error_log = self.copy_root / "error.log"
        self.mockObject(self.upgrade, "current_version", self.version("1.0"))
        exit_process = self.mockObject(self.upgrade.os, "_exit")
        self.addCleanup(exit_process.assert_not_called)

    def mockObject(self, target, name, *args, ):
        patcher = patch.object(target, name, *args)
        mocked = patcher.start()
        self.addCleanup(patcher.stop)
        return mocked

    def writeState(self, attempts, from_version = "1.0", to_version = "2.0", ):
        state = {"from_version": from_version, "to_version": to_version, "attempts": attempts}
        self.upgrade._writeState(state, self.manager)
        return state


class TestCheckAndUpdate(UpgradeTestCase):
    def setUp(self, ):
        super().setUp()
        self.config = {"enable": True, "interval": 100, "last_check": 900, "mode": "notify"}
        self.manager.setting = HDpip.core.data.Data()
        self.manager.setting.data = {"upgrade": self.config}
        self.save = self.mockObject(self.manager.setting, "save")
        self.mockObject(self.upgrade.time, "time", Mock(return_value = 1000))
        self.fetch = self.mockObject(self.upgrade, "_ensureLatestVersion")
        self.fetch.return_value = self.version("2.0")
        self.actions = Mock()
        for name in ("copyToTarget", "launchUpdater", "_notifyThenInstall", "Upgrade"):
            self.actions.attach_mock(self.mockObject(self.upgrade, name), name)

    def assertDispatch(self, mode, ):
        expected = {
            "silent": [call.launchUpdater(True, self.manager)],
            "notify&install": [call._notifyThenInstall(self.manager)],
            "notify": [call.Upgrade(data_manager = self.manager), call.Upgrade().mainloop()],
        }
        self.assertEqual(self.actions.mock_calls, [call.copyToTarget(self.manager)] + expected[mode])

    def testDisabledSkipsEvenWithPendingRetry(self, ):
        self.config.update(enable = False, mode = "silent")
        self.writeState(3)

        self.upgrade.checkAndUpdate(self.manager)

        self.fetch.assert_not_called()
        self.save.assert_not_called()
        self.assertEqual(self.config["last_check"], 900)
        self.assertEqual(self.actions.mock_calls, [])

    def testCooldownAllowsCheckExactlyAtInterval(self, ):
        self.config["last_check"] = 901
        self.fetch.return_value = self.version("1.0")

        self.upgrade.checkAndUpdate(self.manager)

        self.fetch.assert_not_called()
        self.save.assert_not_called()
        self.assertEqual(self.config["last_check"], 901)

        self.config["last_check"] = 900
        self.upgrade.checkAndUpdate(self.manager)

        self.fetch.assert_called_once_with(10.0, self.manager)
        self.save.assert_called_once_with()
        self.assertEqual(self.config["last_check"], 1000)
        self.assertEqual(self.actions.mock_calls, [])

    def testFailedLookupLeavesLastCheckUnchanged(self, ):
        self.fetch.return_value = None

        self.upgrade.checkAndUpdate(self.manager)

        self.fetch.assert_called_once_with(10.0, self.manager)
        self.save.assert_not_called()
        self.assertEqual(self.config["last_check"], 900)
        self.assertEqual(self.actions.mock_calls, [])

    def testCurrentOrOlderVersionDoesNotCopy(self, ):
        for latest in ("1.0", "0.9"):
            with self.subTest(latest = latest):
                self.config["last_check"] = 900
                self.fetch.return_value = self.version(latest)
                self.save.reset_mock()

                self.upgrade.checkAndUpdate(self.manager)

                self.save.assert_called_once_with()
                self.assertEqual(self.config["last_check"], 1000)
                self.assertEqual(self.actions.mock_calls, [])

    def testNewerVersionCopiesBeforeDispatchingByMode(self, ):
        for mode in ("silent", "notify", "notify&install"):
            with self.subTest(mode = mode):
                self.config.update(mode = mode, last_check = 900)
                self.actions.reset_mock()

                self.upgrade.checkAndUpdate(self.manager)

                self.assertDispatch(mode)

    def testPendingRetriesBypassCooldownAndOnlySameTargetDegrades(self, ):
        """同一来源的重试可提前检查，但失败次数不应跨目标版本复用。"""

        for mode in ("silent", "notify&install"):
            for attempts, latest in ((2, "2.0"), (3, "2.0"), (2, "3.0"), (3, "3.0")):
                with self.subTest(mode = mode, attempts = attempts, latest = latest):
                    self.config.update(mode = mode, last_check = 999)
                    self.writeState(attempts)
                    self.fetch.reset_mock()
                    self.fetch.return_value = self.version(latest)
                    self.actions.reset_mock()
                    self.save.reset_mock()

                    self.upgrade.checkAndUpdate(self.manager)

                    expected_mode = "notify" if attempts == 3 and latest == "2.0" else mode
                    self.fetch.assert_called_once_with(10.0, self.manager)
                    self.save.assert_called_once_with()
                    self.assertEqual(self.config["last_check"], 1000)
                    self.assertEqual(self.config["mode"], expected_mode)
                    self.assertDispatch(expected_mode)

    def testUnrelatedOrUnattemptedStateDoesNotBypassCooldown(self, ):
        for from_version, attempts, mode in (("0.9", 3, "silent"), ("1.0", 0, "silent"), ("1.0", 3, "notify")):
            with self.subTest(from_version = from_version, attempts = attempts, mode = mode):
                self.config.update(mode = mode, last_check = 999)
                self.writeState(attempts, from_version = from_version)

                self.upgrade.checkAndUpdate(self.manager)

                self.fetch.assert_not_called()
                self.save.assert_not_called()
                self.assertEqual(self.config["last_check"], 999)
                self.assertEqual(self.actions.mock_calls, [])

    def testCopyFailureLogsAndOnlyShowsErrorForInteractiveModes(self, ):
        self.manager.language = {
            ("upgrade", "title"): "Update",
            ("upgrade", "install_failed"): "Update failed",
            ("upgrade", "know_button"): "OK",
        }
        self.mockObject(self.upgrade, "ss", Mock(return_value = (600, 320)))
        dialog = self.mockObject(self.upgrade.dialog, "DialogTk")
        for mode in ("silent", "notify", "notify&install"):
            with self.subTest(mode = mode):
                self.config.update(mode = mode, last_check = 900)
                self.actions.reset_mock()
                dialog.reset_mock()
                message = f"Copy failed in {mode}"
                self.actions.copyToTarget.side_effect = OSError(message)

                self.upgrade.checkAndUpdate(self.manager)

                self.assertEqual(self.actions.mock_calls, [call.copyToTarget(self.manager)])
                self.assertIn(message, self.error_log.read_text(encoding = "utf-8"))
                if mode == "silent":
                    dialog.assert_not_called()
                else:
                    dialog.assert_called_once_with(
                        size = (600, 320),
                        title = "Update",
                        text = "Update failed",
                        button = [{"text": "OK"}],
                        theme = "danger",
                    )
                    dialog.return_value.mainloop.assert_called_once_with()


class TestUpdaterState(UpgradeTestCase):
    def testMissingOrCorruptStateIsNotRetried(self, ):
        self.copy_root.mkdir()
        for contents in (None, "{broken", "[]"):
            with self.subTest(contents = contents):
                if contents is not None:
                    self.state_path.write_text(contents, encoding = "utf-8")

                self.assertIsNone(self.upgrade._readState(self.manager))
                self.assertEqual(self.upgrade._incrementAttempts(self.manager), 0)
                if contents is None:
                    self.assertFalse(self.state_path.exists())
                else:
                    self.assertEqual(self.state_path.read_text(encoding = "utf-8"), contents)

    def testInvalidStateFieldsAreRejected(self, ):
        for target, attempts in (("invalid", 0), ("1.0", 0), ("0.9", 0), ("2.0", -1), ("2.0", True), ("2.0", "1")):
            with self.subTest(target = target, attempts = attempts):
                self.writeState(attempts, to_version = target)
                self.assertIsNone(self.upgrade._readState(self.manager))

    def testValidStatePersistsConsecutiveAttempts(self, ):
        state = self.writeState(1)
        self.assertEqual(self.upgrade._readState(self.manager), state)

        for attempts in (2, 3):
            with self.subTest(attempts = attempts):
                self.assertEqual(self.upgrade._incrementAttempts(self.manager), attempts)
                self.assertEqual(self.upgrade._readState(self.manager), dict(state, attempts = attempts))

    def testAttemptWriteFailureLogsAndPreservesState(self, ):
        state = self.writeState(2)
        write = self.mockObject(self.upgrade, "_writeState")
        write.side_effect = OSError("State write failed")

        self.assertEqual(self.upgrade._incrementAttempts(self.manager), 0)
        self.assertEqual(self.upgrade._readState(self.manager), state)
        self.assertIn("State write failed", self.error_log.read_text(encoding = "utf-8"))

    def testCleanupKeepsOnlyCopyMatchingCurrentSource(self, ):
        for current, valid_state, keep in (
            ("1.0", True, True),
            ("1.5", True, False),
            ("2.0", True, False),
            ("2.1", True, False),
            ("1.0", False, False),
        ):
            with self.subTest(current = current, valid_state = valid_state):
                self.writeState(2)
                if not valid_state:
                    self.state_path.write_text("{broken", encoding = "utf-8")
                with patch.object(self.upgrade, "current_version", self.version(current)):
                    self.upgrade.cleanupCopy(self.manager)

                self.assertEqual(self.copy_root.exists(), keep)
                self.assertEqual(self.state_path.is_file(), keep)

    def testCopyReusePreservesAttemptsButNewTargetResetsThem(self, ):
        """已有同版本副本保留失败次数，换目标则从零开始。"""

        state = self.writeState(3)
        target = self.copy_root / "HDpip"
        script = target / "gui" / "upgrade.py"
        script.parent.mkdir(parents = True)
        script.touch()
        source = self.copy_root.parent / "fake_package"
        self.mockObject(self.upgrade, "base_dir", source)
        self.mockObject(self.upgrade, "latest_version", self.version("2.0"))
        copy_tree = self.mockObject(self.upgrade.shutil, "copytree")

        self.upgrade.copyToTarget(self.manager)

        copy_tree.assert_not_called()
        self.assertEqual(self.upgrade._readState(self.manager), state)

        with patch.object(self.upgrade, "latest_version", self.version("3.0")):
            self.upgrade.copyToTarget(self.manager)

        copy_tree.assert_called_once()
        self.assertEqual(copy_tree.call_args.args, (source, target))
        self.assertFalse(script.exists())
        self.assertEqual(self.upgrade._readState(self.manager), dict(state, to_version = "3.0", attempts = 0))

    def testPipCommandPinsVersionAndKeepsInterpreterPathIntact(self, ):
        executable = str(self.copy_root.parent / "Python With Spaces" / "python.exe")
        with patch.object(self.upgrade.sys, "executable", executable):
            self.assertEqual(
                self.upgrade.pipCommand("2.0.post1"),
                [executable, "-m", "pip", "install", "--upgrade", "hdpip==2.0.post1"],
            )

    def testSilentUpdaterRestartsOnSuccessAndCountsFailures(self, ):
        run_pip = self.mockObject(self.upgrade.subprocess, "run")
        restart = self.mockObject(self.upgrade, "_launchInstalledBody")
        window = self.mockObject(self.upgrade, "InstallWindow")
        self.writeState(1)
        for returncode, attempts, error in (
            (0, 1, None),
            (1, 2, "pip failed"),
            (None, 3, "pip could not start"),
        ):
            with self.subTest(returncode = returncode):
                run_pip.reset_mock()
                restart.reset_mock()
                run_pip.return_value = subprocess.CompletedProcess([], returncode, stdout = b"pip failed")
                run_pip.side_effect = OSError(error) if returncode is None else None

                self.upgrade.runUpdater(silent = True, data_manager = self.manager)

                run_pip.assert_called_once()
                self.assertEqual(run_pip.call_args.args, (self.upgrade.pipCommand("2.0"),))
                self.assertEqual(self.upgrade._readState(self.manager)["attempts"], attempts)
                window.assert_not_called()
                if error is None:
                    restart.assert_called_once_with()
                    self.assertFalse(self.error_log.exists())
                else:
                    restart.assert_not_called()
                    self.assertIn(error, self.error_log.read_text(encoding = "utf-8"))
