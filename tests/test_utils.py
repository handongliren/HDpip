import io
import pathlib
import subprocess
from unittest import TestCase
from unittest.mock import Mock, call, patch

import pytest

import HDpip

class TestUtils:
    """工具函数测试。"""

    def test_get_base_dir(self, ):
        p = HDpip.core.system.getBaseDir()
        assert p.is_dir()

    def test_get_python_path(self, ):
        p = HDpip.core.system.getPythonPath()
        assert p.is_file()

    def test_get_pip_version(self, ):
        v = HDpip.core.system.getPipVersion()
        assert isinstance(v, HDpip.core.util.Version)

    def test_is_dev(self, ):
        assert isinstance(HDpip.core.system.isDev(), bool)

    def test_hdpip_error(self, ):
        err = HDpip.core.util.HDpipError("test error")
        assert err.message == "test error"
        assert str(err) == "test error"

    def test_multiple_spilt(self, ):
        result = HDpip.core.util.multipleSpilt("a|b.c|d", "|,.")
        assert result == ["a", "b", "c", "d"]

    def test_multiple_spilt_single(self, ):
        result = HDpip.core.util.multipleSpilt("a,b,c", [","])
        assert result == ["a", "b", "c"]

    def test_shell_decode_bytes(self, ):
        result = HDpip.core.system.shellDecode(b"hello")
        assert result == "hello"

    def test_shell_decode_str(self, ):
        result = HDpip.core.system.shellDecode("hello")
        assert result == "hello"

    def test_get_system_version(self, ):
        ver = HDpip.core.system.getSystemVersion()
        assert isinstance(ver, str)
        assert len(ver) > 0

class TestSystemBoundaries(TestCase):
    """系统边界使用替身，不依赖本机编码、操作系统或外部进程。"""

    def test_data_dir_follows_python_executable(self, ):
        system = HDpip.core.system
        python = pathlib.Path("Python With Spaces") / "python.exe"
        with patch.object(system, "getPythonPath", return_value = python):
            self.assertEqual(system.getDataDir(), python.parent / "HDpip")

    def test_belonging_rejects_sibling_with_same_prefix(self, ):
        system = HDpip.core.system
        base = pathlib.Path("fixtures") / "package" / "HDpip"
        data = pathlib.Path("fixtures") / "user" / "HDpip"
        with patch.object(system, "getBaseDir", return_value = base), patch.object(system, "getDataDir", return_value = data):
            for path, expected in (
                (base, True),
                (base / "core" / "data.py", True),
                (data / "setting.json", True),
                (base.with_name("HDpip-extra") / "data.py", False),
                (data.parent, False),
            ):
                with self.subTest(path = path):
                    self.assertEqual(system.isBelongedToHDpip(path), expected)

    def test_shell_decode_fallbacks_and_text_passthrough(self, ):
        system = HDpip.core.system
        with patch.object(system.locale, "getpreferredencoding", return_value = "ascii"):
            for raw, expected in (("原样文本", "原样文本"), ("中文".encode("utf-8"), "中文"), ("中文".encode("gbk"), "中文"), (b"\xff", "ÿ"), (b"", "")):
                with self.subTest(raw = raw):
                    self.assertEqual(system.shellDecode(raw), expected)

    def test_shell_realtime_callbacks_are_ordered(self, ):
        system = HDpip.core.system
        process = Mock()
        process.stdout = io.StringIO(" first \n\nsecond\r\n")
        process.communicate.side_effect = lambda: (process.stdout.read(), None)
        callback = Mock()
        with patch.object(system.subprocess, "Popen", return_value = process) as popen:
            system.shell("COMMAND", callback = callback)
        popen.assert_called_once_with(
            "COMMAND", stdout = subprocess.PIPE, stderr = subprocess.STDOUT,
            universal_newlines = True, shell = True,
        )
        self.assertEqual(callback.call_args_list, [call("first"), call(""), call("second")])
        process.communicate.assert_called_once_with()

    def test_shell_buffered_modes_do_not_call_callback(self, ):
        system = HDpip.core.system
        for merge_error, stderr in ((True, subprocess.STDOUT), (False, subprocess.PIPE)):
            with self.subTest(merge_error = merge_error):
                process = Mock()
                process.communicate.return_value = ("buffered output\n", "error output")
                callback = Mock()
                with patch.object(system.subprocess, "Popen", return_value = process) as popen:
                    self.assertEqual(system.shell("COMMAND", False, callback, merge_error), "buffered output\n")
                popen.assert_called_once_with(
                    "COMMAND", stdout = subprocess.PIPE, stderr = stderr, text = True, shell = True,
                )
                callback.assert_not_called()
                process.communicate.assert_called_once_with()

    def test_system_version_formats_all_platforms(self, ):
        platform = HDpip.core.system.platform
        with patch.object(platform, "machine", return_value = "ARCH"), patch.object(platform, "win32_ver", return_value = ("", "WIN", "", "")), patch.object(platform, "mac_ver", return_value = ("", "MAC", "")), patch.object(platform, "release", return_value = "KERNEL"):
            for name, expected in (("Windows", "Windows WIN (ARCH)"), ("Darwin", "macOS MAC (ARCH)"), ("Linux", "Linux KERNEL (ARCH)")):
                with self.subTest(platform = name), patch.object(platform, "system", return_value = name):
                    self.assertEqual(HDpip.core.system.getSystemVersion(), expected)

class TestUtilityBoundaries(TestCase):
    def test_multiple_split_preserves_empty_fields(self, ):
        util = HDpip.core.util
        self.assertEqual(util.multipleSpilt("a::b|", ["::", "|"]), ["a", "b", ""])
        self.assertEqual(util.multipleSpilt("", ["|"]), [""])
        with self.assertRaises(ValueError):
            util.multipleSpilt("value", [])

    def test_unfinished_raises_project_error(self, ):
        with self.assertRaises(HDpip.core.util.HDpipError):
            HDpip.core.util.unfinished()

    def test_temp_tk_is_destroyed_after_return_or_exception(self, ):
        util = HDpip.core.util
        for fails in (False, True):
            with self.subTest(fails = fails), patch.object(util.tkinter, "Tk") as tk:
                root = tk.return_value

                @util.enableTempTk
                def operation(value, ):
                    root.withdraw.assert_called_once_with()
                    if fails:
                        raise ValueError("operation failed")
                    return value

                if fails:
                    with self.assertRaisesRegex(ValueError, "operation failed"):
                        operation("result")
                else:
                    self.assertEqual(operation("result"), "result")
                root.destroy.assert_called_once_with()
                self.assertEqual(operation.__name__, "operation")
