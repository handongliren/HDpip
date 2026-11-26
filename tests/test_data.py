import json
import math
import pathlib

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
