import json
import math
import pathlib
import re
from contextlib import redirect_stderr
from io import StringIO
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, call, patch

import pytest

import HDpip

class TestData:
    """Data 类单元测试。"""

    @pytest.fixture
    def data_file(self, ):
        return pathlib.Path(__file__).parents[1] / "HDpip" / "setting" / "auto.zh-CN.json"

    def test_open_load_getitem(self, data_file, ):
        d = HDpip.core.data.Data()
        d.open(str(data_file))
        d.load()
        assert isinstance(d["pip"]["mirrors"], list)
        assert len(d["pip"]["mirrors"]) > 0
        assert "name" in d["pip"]["mirrors"][0]

    def test_add_merge(self, data_file, ):
        d = HDpip.core.data.Data()
        d.open(str(data_file))
        d.load()
        merged = (d + {"note": "test"}).data
        assert merged["note"] == "test"

    def test_iadd_merge(self, data_file, ):
        d = HDpip.core.data.Data()
        d.open(str(data_file))
        d.load()
        d += {"note": "inplace"}
        assert d["note"] == "inplace"

    def test_nested_tuple_getitem(self, data_file, ):
        d = HDpip.core.data.Data()
        d.open(str(data_file))
        d.load()
        result = d["pip", "mirrors"]
        assert isinstance(result, list)

    def test_events(self, data_file, ):
        d = HDpip.core.data.Data()
        events = []

        def callback(event_type, event_data):
            events.append(event_type)

        d.registerEvent(callback)
        d.open(str(data_file))
        d.load()
        assert "open" in events
        assert "load" in events

    def test_unregister_event(self, data_file, ):
        d = HDpip.core.data.Data()
        calls = []

        def cb(et, ed):
            calls.append(et)

        d.registerEvent(cb)
        d.unregisterEvent(cb)
        d.open(str(data_file))
        d.load()
        assert len(calls) == 0

class TestCache:
    def test_metadata_persists_on_set_and_ttl_change(self, tmp_path, ):
        manager = HDpip.core.data.DataManager()
        manager.custom_setting = tmp_path / "setting.json"
        manager.custom_language_dir = tmp_path / "language"
        manager.init()
        manager.cache["example"] = "1.0"

        restored = HDpip.core.data.Cache()
        restored.open(manager.custom_cache)
        restored.load()
        assert not restored.isExpired("example")
        timestamp = restored.lastRefresh("example")

        manager.cache.setTTL("example", math.inf)
        restored.load()
        assert restored.lastRefresh("example") == timestamp
        assert not restored.isExpired("example")
        payload = json.loads(manager.custom_cache.read_text(encoding = "utf-8"))
        assert payload["_meta"]["example"]["ttl"] is None

    def test_load_skips_bad_metadata(self, tmp_path, ):
        cache_path = tmp_path / "cache.json"
        cache_path.write_text(json.dumps({
            "data": {"valid": "1.0", "invalid": "2.0"}, 
            "_meta": {"valid": {"ts": 1, "ttl": None}, "invalid": {"ts": 1, "ttl": "bad"}}, 
        }), encoding = "utf-8")
        cache = HDpip.core.data.Cache()
        cache.open(cache_path)
        assert cache.load() == {"valid": "1.0", "invalid": "2.0"}
        assert not cache.isExpired("valid")
        assert cache.isExpired("invalid")

    def test_read_integer_path(self, ):
        cache = HDpip.core.data.Cache()
        cache.data = [{"version": "1.0"}]
        assert cache[0] == {"version": "1.0"}
        assert cache[0, "version"] == "1.0"


class TestDataContracts(TestCase):
    def test_nested_set_reports_old_value_and_new_key(self, ) -> None:
        data = HDpip.core.data.Data()
        data.data = {"rows": [{"name": "before"}]}
        observer = Mock()
        data.registerEvent(observer)

        existing = ("rows", 0, "name")
        new_key = ["rows", 0, "enabled"]
        data[existing] = "after"
        data[new_key] = True

        self.assertEqual(data.data, {"rows": [{"name": "after", "enabled": True}]})
        self.assertEqual(observer.call_args_list, [
            call("__setitem__", {"key": existing, "value": "after", "old_value": "before"}),
            call("__setitem__", {"key": new_key, "value": True, "old_value": None}),
        ])

    def test_nested_delete_reports_removed_value(self, ) -> None:
        data = HDpip.core.data.Data()
        data.data = {"rows": [{"name": "first"}, {"name": "second"}]}
        observer = Mock()
        data.registerEvent(observer)

        list_index = ["rows", 0]
        dict_key = ("rows", 0, "name")
        del data[list_index]
        self.assertEqual(data.__delitem__(dict_key), "second")

        self.assertEqual(data.data, {"rows": [{}]})
        self.assertEqual(observer.call_args_list, [
            call("__delitem__", {"key": list_index, "old_value": {"name": "first"}}),
            call("__delitem__", {"key": dict_key, "old_value": "second"}),
        ])

    def test_invalid_set_and_delete_leave_data_and_observers_unchanged(self, ) -> None:
        for key, error in (
            ((), ValueError),
            ([], ValueError),
            (1.5, TypeError),
            (("rows", "name"), TypeError),
            (("missing", "name"), KeyError),
            (("rows", 1, "name"), IndexError),
            (("rows", 1), IndexError),
        ):
            for operation in ("set", "delete"):
                with self.subTest(key = key, operation = operation):
                    data = HDpip.core.data.Data()
                    data.data = {"rows": [{"name": "original"}]}
                    observer = Mock()
                    data.registerEvent(observer)

                    with self.assertRaises(error):
                        if operation == "set":
                            data[key] = "new"
                        else:
                            del data[key]

                    self.assertEqual(data.data, {"rows": [{"name": "original"}]})
                    observer.assert_not_called()

    def test_atomic_save_failure_preserves_original_without_save_event(self, ) -> None:
        with TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "data.json"
            original = (json.dumps({"value": "original"}) + "\r\n").encode("utf-8")
            path.write_bytes(original)
            data = HDpip.core.data.Data()
            data.open(path)
            data.load()
            observer = Mock()
            data.registerEvent(observer)

            with self.subTest(stage = "serialize"):
                data.data = {"value": object()}
                with self.assertRaises(TypeError):
                    data.save()
                self.assertEqual(path.read_bytes(), original)
                observer.assert_not_called()

            with self.subTest(stage = "replace"):
                data.data = {"value": "updated"}
                with patch.object(pathlib.Path, "replace", side_effect = OSError("replace failed")):
                    with self.assertRaisesRegex(OSError, "replace failed"):
                        data.save()
                self.assertEqual(path.read_bytes(), original)
                observer.assert_not_called()

            data.save()
            self.assertEqual(json.loads(path.read_bytes()), {"value": "updated"})
            observer.assert_called_once_with("save", {"data": {"value": "updated"}})

    def test_iterator_restarts_on_iter_after_partial_consumption_and_exhaustion(self, ) -> None:
        data = HDpip.core.data.Data()
        data.data = ["first", "second"]

        self.assertEqual(next(data), "first")
        self.assertIs(iter(data), data)
        self.assertEqual(next(data), "first")
        self.assertEqual(next(data), "second")
        with self.assertRaises(StopIteration):
            next(data)
        self.assertEqual(list(data), ["first", "second"])

    def test_list_add_leaves_both_operands_unchanged(self, ) -> None:
        left = HDpip.core.data.Data()
        left.data = ["one", "two"]
        right = HDpip.core.data.Data()
        right.data = ["three"]
        self.assertEqual(next(left), "one")

        merged = left + right

        self.assertIsNot(merged, left)
        self.assertEqual(list(merged), ["one", "two", "three"])
        self.assertEqual(next(left), "two")
        self.assertEqual(left.data, ["one", "two"])
        self.assertEqual(right.data, ["three"])

    def test_observer_is_deduplicated_and_failure_does_not_block_next(self, ) -> None:
        data = HDpip.core.data.Data()
        data.data = {}
        broken = Mock(side_effect = RuntimeError("observer failed"))
        healthy = Mock()
        for observer in (broken, broken, healthy, healthy):
            data.registerEvent(observer)

        with redirect_stderr(StringIO()):
            data["value"] = 42

        expected = {"key": "value", "value": 42, "old_value": None}
        broken.assert_called_once_with("__setitem__", expected)
        healthy.assert_called_once_with("__setitem__", expected)
        self.assertEqual(data.data, {"value": 42})


class TestCacheContracts(TestCase):
    def setUp(self, ) -> None:
        clock = patch("HDpip.core.data.time", autospec = True)
        self.clock = clock.start().time
        self.addCleanup(clock.stop)
        self.clock.return_value = 100
        self.cache = HDpip.core.data.Cache(ttl = 10)
        self.cache.data = {}

    def test_get_refreshes_once_at_exact_ttl_boundary(self, ) -> None:
        refresh = Mock(return_value = "fresh")
        self.cache.registerRefresh("pkg", refresh)
        self.cache["pkg"] = "old"
        self.assertEqual(self.cache.lastRefresh("pkg"), 100)

        self.clock.return_value = 109
        self.assertEqual(self.cache.get("pkg"), "old")
        refresh.assert_not_called()

        self.clock.return_value = 110
        self.assertEqual(self.cache.get("pkg"), "fresh")
        self.assertEqual(self.cache.get("pkg"), "fresh")
        self.assertEqual(self.cache.lastRefresh("pkg"), 110)
        refresh.assert_called_once_with("pkg")

    def test_refresh_priority_uses_exact_then_first_fullmatch_then_fallback(self, ) -> None:
        exact = Mock(return_value = "exact")
        first = Mock(return_value = "first regex")
        second = Mock(return_value = "second regex")
        fallback = Mock(return_value = "fallback")
        self.cache.registerRefresh(re.compile(r"pkg-\d+"), first)
        self.cache.registerRefresh(re.compile(r"pkg-\w+"), second)
        self.cache.registerRefresh(None, fallback)
        self.cache.registerRefresh("pkg-1", exact)

        for key, value in (
            ("pkg-1", "exact"),
            ("pkg-2", "first regex"),
            ("pkg-alpha", "second regex"),
            ("prefix-pkg-3", "fallback"),
            ("pkg-3.suffix", "fallback"),
        ):
            with self.subTest(key = key):
                self.assertEqual(self.cache.get(key), value)

        exact.assert_called_once_with("pkg-1")
        first.assert_called_once_with("pkg-2")
        second.assert_called_once_with("pkg-alpha")
        self.assertEqual(fallback.call_args_list, [call("prefix-pkg-3"), call("pkg-3.suffix")])

    def test_unregister_removes_exact_rule_and_only_matching_regex_flags(self, ) -> None:
        exact = Mock(return_value = "exact")
        sensitive = Mock(return_value = "case sensitive")
        insensitive = Mock(return_value = "case insensitive")
        fallback = Mock(return_value = "fallback")
        self.cache.registerRefresh("pkg", exact)
        self.cache.registerRefresh(re.compile(r"pkg"), sensitive)
        self.cache.registerRefresh(re.compile(r"pkg", re.IGNORECASE), insensitive)
        self.cache.registerRefresh(None, fallback)

        self.cache.unregisterRefresh("pkg")
        self.assertEqual(self.cache.refresh("pkg"), "case sensitive")
        self.cache.unregisterRefresh(re.compile(r"pkg"))
        self.assertEqual(self.cache.refresh("pkg"), "case insensitive")
        self.cache.unregisterRefresh(None)
        for key in ("pkg", "other"):
            with self.subTest(key = key), self.assertRaises(KeyError):
                self.cache.refresh(key)

        exact.assert_not_called()
        sensitive.assert_called_once_with("pkg")
        insensitive.assert_called_once_with("pkg")
        fallback.assert_not_called()

    def test_infinite_ttl_works_as_default_rule_override_and_per_key_setting(self, ) -> None:
        refresh = Mock(return_value = "unexpected refresh")
        self.cache.registerRefresh(None, refresh)
        self.cache.registerRefresh("rule", refresh, ttl = math.inf)
        self.cache["rule"] = "rule value"
        self.cache["key"] = "key value"
        self.cache.setTTL("key", math.inf)
        self.cache.setDefaultTTL(math.inf)
        self.cache["default"] = "default value"

        self.clock.return_value = 10**9
        self.assertEqual(self.cache.isExpired(None), {"rule": False, "key": False, "default": False})
        self.assertEqual(self.cache.get(None), {"rule": "rule value", "key": "key value", "default": "default value"})
        refresh.assert_not_called()

    def test_changed_default_ttl_applies_on_next_refresh_not_retroactively(self, ) -> None:
        refresh = Mock(return_value = "fresh")
        self.cache.registerRefresh("pkg", refresh)
        self.cache["pkg"] = "old"
        self.cache.setDefaultTTL(30)

        self.clock.return_value = 110
        self.assertTrue(self.cache.isExpired("pkg"))
        self.assertEqual(self.cache.get("pkg"), "fresh")
        self.clock.return_value = 139
        self.assertFalse(self.cache.isExpired("pkg"))
        self.clock.return_value = 140
        self.assertTrue(self.cache.isExpired("pkg"))
        refresh.assert_called_once_with("pkg")

    def test_get_without_rule_returns_stale_value_but_raises_for_missing_key(self, ) -> None:
        self.cache["existing"] = "old"
        self.clock.return_value = 110

        self.assertTrue(self.cache.isExpired("existing"))
        self.assertEqual(self.cache.get("existing"), "old")
        self.assertEqual(self.cache.lastRefresh("existing"), 100)
        with self.assertRaises(KeyError):
            self.cache.get("missing")

    def test_tuple_path_refreshes_top_level_before_reading_nested_value(self, ) -> None:
        self.cache["pkg"] = {"versions": ["old"]}
        refresh = Mock(return_value = {"versions": ["fresh"]})
        self.cache.registerRefresh("pkg", refresh)
        self.clock.return_value = 110

        self.assertEqual(self.cache["pkg", "versions", 0], "fresh")
        self.assertEqual(self.cache[["pkg", "versions", 0]], "fresh")
        self.assertEqual(self.cache.lastRefresh("pkg"), 110)
        refresh.assert_called_once_with("pkg")

    def test_failed_refresh_propagates_without_replacing_old_value_or_timestamp(self, ) -> None:
        self.cache["pkg"] = "old"
        refresh = Mock(side_effect = RuntimeError("refresh failed"))
        self.cache.registerRefresh("pkg", refresh)
        observer = Mock()
        self.cache.registerEvent(observer)
        self.clock.return_value = 110

        with self.assertRaisesRegex(RuntimeError, "refresh failed"):
            self.cache.get("pkg")

        refresh.assert_called_once_with("pkg")
        observer.assert_not_called()
        self.assertEqual(self.cache.lastRefresh("pkg"), 100)
        self.cache.unregisterRefresh("pkg")
        self.assertEqual(self.cache.get("pkg"), "old")

    def test_batch_get_refreshes_only_selected_existing_keys(self, ) -> None:
        self.cache["pkg-1"] = "old"
        self.cache["pkg-1.extra"] = "other old"
        refresh = Mock(side_effect = str.upper)
        self.cache.registerRefresh(None, refresh)
        self.clock.return_value = 110

        self.assertEqual(self.cache.get(re.compile(r"pkg-\d+")), {"pkg-1": "PKG-1"})
        self.assertEqual(self.cache.get(re.compile(r"missing")), {})
        refresh.assert_called_once_with("pkg-1")
        self.assertEqual(self.cache.get(None), {"pkg-1": "PKG-1", "pkg-1.extra": "PKG-1.EXTRA"})
        self.assertEqual(refresh.call_args_list, [call("pkg-1"), call("pkg-1.extra")])

    def test_clear_handles_exact_pattern_and_all_without_leaving_timestamps(self, ) -> None:
        for key in ("pkg-1", "pkg-2", "pkg-3", "pkg-3.extra"):
            self.cache[key] = key

        self.cache.clear("missing")
        self.cache.clear("pkg-1")
        with self.assertRaises(KeyError):
            self.cache.get("pkg-1")
        self.assertIsNone(self.cache.lastRefresh("pkg-1"))
        self.cache.clear(re.compile(r"pkg-\d+"))
        self.assertEqual(self.cache.get(None), {"pkg-3.extra": "pkg-3.extra"})
        self.assertIsNone(self.cache.lastRefresh("pkg-2"))
        self.assertIsNone(self.cache.lastRefresh("pkg-3"))
        self.assertEqual(self.cache.lastRefresh("pkg-3.extra"), 100)
        self.cache.clear()
        self.assertEqual(self.cache.get(None), {})
        self.assertIsNone(self.cache.lastRefresh("pkg-3.extra"))

    def test_refresh_stale_skips_missing_fresh_and_unrefreshable_keys(self, ) -> None:
        for key in ("pkg-1", "pkg-2.extra", "unrefreshable"):
            self.cache[key] = "old"
        refresh = Mock(return_value = "fresh")
        self.cache.registerRefresh(re.compile(r"pkg-.*"), refresh)
        self.clock.return_value = 110
        self.cache["pkg-3"] = "still valid"

        self.cache.refreshStale("pkg-missing")
        refresh.assert_not_called()
        self.cache.refreshStale(re.compile(r"pkg-\d+"))
        refresh.assert_called_once_with("pkg-1")
        self.cache.refreshStale()
        self.assertEqual(refresh.call_args_list, [call("pkg-1"), call("pkg-2.extra")])
        self.assertEqual(self.cache.get("pkg-3"), "still valid")
        self.assertEqual(self.cache.get("unrefreshable"), "old")
        self.assertEqual(self.cache.lastRefresh("unrefreshable"), 100)

    def test_load_legacy_and_round_trip_new_format_with_finite_ttl(self, ) -> None:
        with TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "cache.json"
            path.write_text(json.dumps({"pkg": "legacy"}), encoding = "utf-8")
            self.cache.open(path)
            self.assertEqual(self.cache.load(), {"pkg": "legacy"})
            self.assertIsNone(self.cache.lastRefresh("pkg"))
            self.assertTrue(self.cache.isExpired("pkg"))

            self.cache["pkg"] = "updated"
            self.cache.save()
            restored = HDpip.core.data.Cache(ttl = 30)
            restored.open(path)
            self.assertEqual(restored.load(), {"pkg": "updated"})
            self.assertEqual(restored.lastRefresh("pkg"), 100)
            self.clock.return_value = 109
            self.assertFalse(restored.isExpired("pkg"))
            self.clock.return_value = 110
            self.assertTrue(restored.isExpired("pkg"))

    def test_load_rejects_invalid_data_structures_without_replacing_cache(self, ) -> None:
        self.cache["existing"] = "old"
        with TemporaryDirectory() as directory:
            path = pathlib.Path(directory) / "cache.json"
            self.cache.open(path)
            observer = Mock()
            self.cache.registerEvent(observer)

            for payload in ("not a cache", {"data": None, "_meta": {}}):
                with self.subTest(payload = payload):
                    path.write_text(json.dumps(payload), encoding = "utf-8")
                    with self.assertRaises(ValueError):
                        self.cache.load()
                    self.assertEqual(self.cache.get("existing"), "old")
                    self.assertEqual(self.cache.lastRefresh("existing"), 100)
                    observer.assert_not_called()


class TestDataManagerContracts(TestCase):
    def setUp(self, ) -> None:
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = pathlib.Path(directory.name).resolve()
        defaults = root / "defaults"
        self.user_dir = root / "user"
        (defaults / "setting").mkdir(parents = True)
        (defaults / "language").mkdir()
        (defaults / "setting" / "global.json").write_text(json.dumps({
            "language": "en",
            "upgrade": {"last_check": 0},
        }), encoding = "utf-8")
        (defaults / "language" / "en.json").write_text(json.dumps({"title": "Default"}), encoding = "utf-8")
        for path_patch in (
            patch("HDpip.core.data.system.getBaseDir", return_value = defaults),
            patch("HDpip.core.data.system.getDataDir", return_value = self.user_dir),
        ):
            path_patch.start()
            self.addCleanup(path_patch.stop)

        latest = patch("HDpip.core.pip_api.getLatestVersion", autospec = True, return_value = None)
        self.latest = latest.start()
        self.addCleanup(latest.stop)
        self.manager = HDpip.core.data.DataManager()

    def test_init_preserves_data_instances_unsaved_changes_and_observers(self, ) -> None:
        self.manager.init()
        setting = self.manager.setting
        language = self.manager.language
        cache = self.manager.cache
        observer = Mock()
        setting.registerEvent(observer)
        setting["unsaved"] = True
        observer.reset_mock()

        self.manager.init()

        self.assertIs(self.manager.setting, setting)
        self.assertIs(self.manager.language, language)
        self.assertIs(self.manager.cache, cache)
        self.assertTrue(setting["unsaved"])
        observer.reset_mock()
        setting["unsaved"] = False
        observer.assert_called_once_with("__setitem__", {"key": "unsaved", "value": False, "old_value": True})

    def test_init_migrates_legacy_upgrade_setting_without_losing_other_values(self, ) -> None:
        self.manager.custom_language_dir.mkdir(parents = True)
        for legacy, expected in (
            ({}, {"last_check": 0}),
            ({"upgrade": True}, {"last_check": 0}),
            ({"upgrade": {"notify": False}}, {"notify": False, "last_check": 0}),
            ({"upgrade": {"last_check": 42}}, {"last_check": 42}),
        ):
            with self.subTest(legacy = legacy):
                settings = {"language": "en", "other": "preserved", **legacy}
                self.manager.custom_setting.write_text(json.dumps(settings), encoding = "utf-8")
                manager = HDpip.core.data.DataManager()
                manager.init()

                migrated = {"language": "en", "other": "preserved", "upgrade": expected}
                self.assertEqual(manager.setting.data, migrated)
                self.assertEqual(json.loads(manager.custom_setting.read_bytes()), migrated)

    def test_init_recovers_from_corrupt_cache_and_can_persist_new_values(self, ) -> None:
        self.user_dir.mkdir()
        cache_path = self.user_dir / "cache.json"
        cache_path.write_text("{broken JSON", encoding = "utf-8")

        self.manager.init()
        self.assertEqual(self.manager.cache.get(None), {})
        self.manager.cache["pkg"] = "1.0"

        restored = HDpip.core.data.Cache()
        restored.open(cache_path)
        self.assertEqual(restored.load(), {"pkg": "1.0"})
        self.latest.assert_not_called()

    def test_custom_language_wins_for_same_code_and_missing_code_raises(self, ) -> None:
        self.manager.custom_language_dir.mkdir(parents = True)
        custom = {"title": "Customized"}
        (self.manager.custom_language_dir / "en.json").write_text(json.dumps(custom), encoding = "utf-8")

        self.manager.init()

        self.assertEqual(self.manager.language.data, custom)
        with self.assertRaises(FileNotFoundError):
            self.manager.getLanguage("missing")
        self.assertEqual(self.manager.language.data, custom)

    def test_failed_latest_lookup_leaves_existing_and_missing_entries_unchanged(self, ) -> None:
        self.manager.init()
        cache = self.manager.cache
        cache["existing"] = "1.0"
        original_file = self.manager.custom_cache.read_bytes()
        original_timestamp = cache.lastRefresh("existing")

        for key in ("existing", "missing"):
            with self.subTest(key = key), self.assertRaises(KeyError):
                cache.refresh(key)

        self.assertEqual(self.latest.call_args_list, [call("existing"), call("missing")])
        self.assertEqual(cache.data, {"existing": "1.0"})
        self.assertEqual(cache.lastRefresh("existing"), original_timestamp)
        self.assertIsNone(cache.lastRefresh("missing"))
        self.assertEqual(self.manager.custom_cache.read_bytes(), original_file)
