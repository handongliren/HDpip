import inspect
import json
import pathlib
from unittest import TestCase, expectedFailure
from unittest.mock import Mock, patch

import pytest

import HDpip

class TestPipApi:
    """pip API 测试（非破坏性）。"""

    def test_pip_head(self, ):
        head = HDpip.core.pip_api.pip_head
        assert "-m pip" in head

    def test_version(self, ):
        v = HDpip.core.pip_api.version()
        assert "pip_version" in v
        assert isinstance(v["pip_version"], HDpip.core.util.Version)
        assert "python_version" in v

    def test_list(self, ):
        pkgs = HDpip.core.pip_api.list_()
        assert isinstance(pkgs, list)
        assert any(p["name"] == "pip" for p in pkgs)

    def test_show(self, ):
        info = HDpip.core.pip_api.show("pip")
        assert info is not None
        assert info["Name"] == "pip"
        assert "Version" in info

class TestPipCommands(TestCase):
    """用替身验证 pip 参数，不安装或卸载真实软件包。"""

    def setUp(self, ):
        self.api = HDpip.core.pip_api
        self.head = self.api.getPip(pathlib.Path("Python With Spaces") / "python.exe")
        self.shell_signature = inspect.signature(self.api.system.shell)
        patcher = patch.object(self.api.system, "shell", return_value = "")
        self.shell = patcher.start()
        self.addCleanup(patcher.stop)

    def test_get_pip_quotes_python_path(self, ):
        python = pathlib.Path("Python With Spaces") / "python.exe"
        self.assertEqual(self.head, f"\"{python}\" -m pip")

    def test_version_parses_crlf_and_path_with_spaces(self, ):
        path = pathlib.Path("Python With Spaces") / "Lib" / "site-packages" / "pip"
        self.shell.return_value = f"pip 25.2 from {path} (python 3.10)\r\n"
        self.assertEqual(self.api.version(self.head), {
            "pip_version": HDpip.core.util.Version("25.2"),
            "pip_path": path,
            "python_version": HDpip.core.util.Version("3.10"),
        })
        self.shell.assert_called_once_with(f"{self.head} -V", False)

    def test_list_options_and_json_result(self, ):
        packages = [{"name": "example", "version": "1.0"}]
        self.shell.return_value = json.dumps(packages)
        for option, suffix in ((None, ""), ("", ""), ("--outdated --local", " --outdated --local")):
            with self.subTest(option = option):
                self.shell.reset_mock()
                self.assertEqual(self.api.list_(option, self.head), packages)
                self.shell.assert_called_once_with(
                    f"{self.head} list --format=json{suffix}", False, merge_error = False,
                )

    def test_list_empty_and_invalid_json(self, ):
        self.shell.return_value = "[]"
        self.assertEqual(self.api.list_(pip_head = self.head), [])
        self.shell.return_value = "not json"
        with self.assertRaises(json.JSONDecodeError):
            self.api.list_(pip_head = self.head)

    def test_show_parses_metadata_and_missing_package(self, ):
        for output, expected in (("Name: example\nVersion: 1.0.0\n", {"Name": "example", "Version": "1.0.0"}), ("", None)):
            with self.subTest(output = output):
                self.shell.reset_mock()
                self.shell.return_value = output
                self.assertEqual(self.api.show("example", self.head), expected)
                self.shell.assert_called_once_with(f"{self.head} show example", False, merge_error = False)

    def test_install_passes_mirror_and_callback(self, ):
        callback = Mock()
        self.shell.return_value = "installed"
        for index, suffix in (
            (None, ""),
            ("", ""),
            ("https://pypi.org/simple/", " -i https://pypi.org/simple/ --trusted-host pypi.org"),
        ):
            with self.subTest(index = index):
                self.shell.reset_mock()
                self.assertEqual(self.api.install("example==1.0", callback, index, self.head), "installed")
                self.shell.assert_called_once_with(f"{self.head} install example==1.0{suffix}", True, callback)

    def test_uninstall_is_noninteractive(self, ):
        self.shell.return_value = "uninstalled"
        self.assertEqual(self.api.uninstall("example", pip_head = self.head), "uninstalled")
        self.assertEqual(self.shell.call_args.args[0], f"{self.head} uninstall example --yes")

    @expectedFailure
    def test_uninstall_forwards_callback(self, ):
        """已知缺陷：uninstall 未向 shell 传递调用者提供的回调。"""

        callback = Mock()
        self.api.uninstall("example", callback, self.head)
        self.shell.assert_called_once()
        arguments = self.shell_signature.bind(*self.shell.call_args.args, **self.shell.call_args.kwargs)
        arguments.apply_defaults()
        self.assertIs(arguments.arguments["callback"], callback)
        self.assertTrue(arguments.arguments["realtime"])

class TestPackageIndex(TestCase):
    """离线覆盖 Simple API 的版本选择和失败边界。"""

    def setUp(self, ):
        self.api = HDpip.core.pip_api
        self.response = Mock()
        self.response.__enter__ = Mock(return_value = self.response)
        self.response.__exit__ = Mock(return_value = False)
        patcher = patch.object(self.api.urllib.request, "urlopen", return_value = self.response)
        self.urlopen = patcher.start()
        self.addCleanup(patcher.stop)

    def test_latest_json_uses_version_order_and_ignores_invalid(self, ):
        self.response.read.return_value = json.dumps({"versions": ["1.9", "1.10", "invalid", "1.10rc1"]}).encode()
        self.assertEqual(self.api.getLatestVersion("example"), HDpip.core.util.Version("1.10"))
        request = self.urlopen.call_args.args[0]
        self.assertEqual(request.full_url, "https://pypi.org/simple/example/")
        self.assertEqual(request.get_header("Accept"), "application/vnd.pypi.simple.v1+json")
        self.assertEqual(self.urlopen.call_args.kwargs, {"timeout": 30})
        self.response.__exit__.assert_called_once()

    def test_custom_mirror_normalizes_trailing_slash(self, ):
        self.response.read.return_value = b"{\"versions\": [\"2.0\"]}"
        for mirror in ("https://test.pypi.org/simple", "https://test.pypi.org/simple/"):
            with self.subTest(mirror = mirror):
                self.assertEqual(self.api.getLatestVersion("example", mirror), HDpip.core.util.Version("2.0"))
                self.assertEqual(self.urlopen.call_args.args[0].full_url, "https://test.pypi.org/simple/example/")

    def test_missing_versions_and_malformed_responses_return_none(self, ):
        for body in ("", "not json", "[]", "{}", "{\"versions\": \"1.0\"}", "{\"versions\": []}", "{\"versions\": [\"bad\", \"also-bad\"]}"):
            with self.subTest(body = body):
                self.response.read.return_value = body.encode()
                self.assertIsNone(self.api.getLatestVersion("example"))

    def test_transport_and_read_errors_return_none(self, ):
        self.urlopen.side_effect = TimeoutError("offline")
        self.assertIsNone(self.api.getLatestVersion("example"))
        self.urlopen.side_effect = None
        self.response.read.side_effect = OSError("connection closed")
        self.assertIsNone(self.api.getLatestVersion("example"))
        self.response.__exit__.assert_called_once()

    def test_html_sdist_fallback(self, ):
        self.response.read.return_value = (
            b"<a href=\"example-1.9.tar.gz\">example-1.9.tar.gz</a>\n"
            b"<a href=\"example-1.10.tar.gz\">example-1.10.tar.gz</a>\n"
            b"<a href=\"invalid.tar.gz\">invalid.tar.gz</a>"
        )
        self.assertEqual(self.api.getLatestVersion("example"), HDpip.core.util.Version("1.10"))

    @expectedFailure
    def test_html_wheel_only_index(self, ):
        """已知缺陷：wheel 解析结果有四项，当前实现只按两项解包。"""

        self.response.read.return_value = b"<a href=\"example-2.0-py3-none-any.whl\">example-2.0-py3-none-any.whl</a>"
        self.assertEqual(self.api.getLatestVersion("example"), HDpip.core.util.Version("2.0"))

    def test_mirror_speed_sorts_failures_and_skips_test_indexes(self, ):
        mirrors = [
            {"url": "https://pypi.org/simple/"},
            {"url": "https://test.pypi.org/simple/", "test": True},
            {"url": "https://pypi.org/simple/example/"},
            {"url": "https://pypi.org/simple/pip/"},
        ]
        self.urlopen.side_effect = [Mock(), TimeoutError("offline"), Mock()]
        with patch.object(self.api.time, "time", side_effect = [0, 0.5, 1, 2, 2.1]):
            result = self.api.compareMirrorSpeed(mirrors, timeout = 1.0)
        self.assertEqual([item["url"] for item in result], [mirrors[3]["url"], mirrors[0]["url"], mirrors[2]["url"]])
        for actual, expected in zip(result, (0.1, 0.5, 1.0)):
            self.assertAlmostEqual(actual["time"], expected)
        self.assertEqual(self.urlopen.call_count, 3)
        self.assertTrue(all(call.kwargs == {"timeout": 1.0} for call in self.urlopen.call_args_list))

    def test_no_mirrors_does_not_open_network(self, ):
        self.assertEqual(self.api.compareMirrorSpeed([]), [])
        self.urlopen.assert_not_called()
