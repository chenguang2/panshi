"""plugin-metadata-dual-legs：插件元数据双阶段腿（HTTP + stream）契约。"""

import json
from types import SimpleNamespace

import pytest

from app.services import plugin_metadata_legs as legs


class _Client:
    """记录逐腿调用顺序；可按腿注入异常。"""

    def __init__(self, fail: dict[str, Exception] | None = None):
        self.calls: list[str] = []
        self.fail = fail or {}
        self.http_meta: dict = {}
        self.stream_meta: dict = {}

    def _record(self, leg: str, action: str):
        self.calls.append(f"{leg}:{action}")
        if leg in self.fail:
            raise self.fail[leg]

    def create_plugin_metadata(self, name, data):
        self._record("http", "write")
        self.http_meta[name] = data
        return {"ok": True}

    def create_plugin_metadata_stream(self, name, data):
        self._record("stream", "write")
        self.stream_meta[name] = data
        return {"ok": True}

    def delete_plugin_metadata(self, name):
        self._record("http", "delete")
        return {"ok": True}

    def delete_plugin_metadata_stream(self, name):
        self._record("stream", "delete")
        return {"ok": True}

    def reload_plugins(self):
        self._record("http", "reload")
        return {"ok": True}

    def reload_plugins_stream(self):
        self._record("stream", "reload")
        return {"ok": True}

    def list_plugin_metadata(self):
        self._record("http", "list")
        return [{"key": f"/panshi/plugin_metadata/{n}", "value": v} for n, v in self.http_meta.items()]

    def list_plugin_metadata_stream(self):
        self._record("stream", "list")
        return [{"key": f"/panshi/plugin_metadata/{n}", "value": v} for n, v in self.stream_meta.items()]


class TestLegsDeclaration:
    def test_log_process_is_dual_leg(self):
        assert legs.legs_for("log_process") == ("http", "stream")

    def test_data_center_http_only(self):
        assert legs.legs_for("data_center") == ("http",)

    def test_unknown_plugin_defaults_http(self):
        assert legs.legs_for("not-a-plugin") == ("http",)


class TestPublish:
    def test_dual_leg_publish_order(self):
        c = _Client()
        legs.publish(c, "log_process", {"logs": {}})
        assert c.calls == ["http:write", "stream:write"]

    def test_http_only_plugin_single_leg(self):
        c = _Client()
        legs.publish(c, "data_center", {"k": 1})
        assert c.calls == ["http:write"]

    def test_stream_failure_is_labeled(self):
        c = _Client(fail={"stream": RuntimeError("Edge 管理面请求失败（404）")})
        with pytest.raises(RuntimeError) as ei:
            legs.publish(c, "log_process", {})
        assert "stream 腿失败" in str(ei.value)
        assert "404" in str(ei.value)

    def test_no_404_tolerance(self):
        """用户裁决：不做 404 容忍——stream 404 必须整体失败。"""
        c = _Client(fail={"stream": RuntimeError("404 Not Found")})
        with pytest.raises(RuntimeError):
            legs.publish(c, "log_process", {})


class TestDeleteAndReload:
    def test_delete_both_legs(self):
        c = _Client()
        legs.delete(c, "log_process")
        assert c.calls == ["http:delete", "stream:delete"]

    def test_reload_per_leg(self):
        c = _Client()
        legs.reload(c, ("http", "stream"))
        assert c.calls == ["http:reload", "stream:reload"]

    def test_reload_http_only(self):
        c = _Client()
        legs.reload(c, legs.legs_for("data_center"))
        assert c.calls == ["http:reload"]


class TestFetchMerged:
    def test_http_only_entry(self):
        c = _Client()
        c.http_meta["data_center"] = {"a": 1}
        entries, warnings = legs.fetch_merged(c)
        assert entries == [{"key": "/panshi/plugin_metadata/data_center", "value": {"a": 1}}]
        assert warnings == []

    def test_stream_only_entry_kept(self):
        c = _Client()
        c.stream_meta["dns_upstream"] = {"hosts": {}}
        entries, _ = legs.fetch_merged(c)
        assert entries[0]["key"].endswith("dns_upstream")

    def test_divergent_legs_prefer_http_and_warn(self):
        c = _Client()
        c.http_meta["log_process"] = {"logs": {"a.log": {}}}
        c.stream_meta["log_process"] = {"logs": {"b.log": {}}}
        entries, warnings = legs.fetch_merged(c)
        assert json.loads(json.dumps(entries[0]["value"])) == {"logs": {"a.log": {}}}
        assert any("不一致" in w and "HTTP 腿" in w for w in warnings)

    def test_equal_legs_no_warning(self):
        c = _Client()
        cfg = {"logs": {"a.log": {}}}
        c.http_meta["log_process"] = cfg
        c.stream_meta["log_process"] = cfg
        _, warnings = legs.fetch_merged(c)
        assert warnings == []


class TestDriftLegDetection:
    def _entries(self, http_cfg, stream_cfg):
        from app.services.drift_detection import _entries_from_leg_pairs

        return _entries_from_leg_pairs({"log_process": {"http": http_cfg, "stream": stream_cfg}})

    def test_stream_missing_reports_drift(self):
        from app.services.drift_detection import _merge_node_diffs, DRIFT_TYPE_REGISTRY

        conf = DRIFT_TYPE_REGISTRY["plugin_metadata"]
        baseline = json.dumps({"logs": {"a.log": {}}})
        per_node = {"n1": self._entries({"logs": {"a.log": {}}}, None)[0]}
        status, reason, _ = _merge_node_diffs(baseline, conf, per_node)
        assert status == "drift"
        assert "stream 腿缺失" in reason

    def test_divergent_leg_content_reports_drift(self):
        from app.services.drift_detection import _merge_node_diffs, DRIFT_TYPE_REGISTRY

        conf = DRIFT_TYPE_REGISTRY["plugin_metadata"]
        baseline = json.dumps({"logs": {"a.log": {}}})
        per_node = {"n1": self._entries({"logs": {"a.log": {}}}, {"logs": {"b.log": {}}})[0]}
        status, reason, _ = _merge_node_diffs(baseline, conf, per_node)
        assert status == "drift"
        assert "内容不一致" in reason

    def test_equal_legs_no_drift(self):
        from app.services.drift_detection import _merge_node_diffs, DRIFT_TYPE_REGISTRY

        conf = DRIFT_TYPE_REGISTRY["plugin_metadata"]
        cfg = {"logs": {"a.log": {}}}
        per_node = {"n1": self._entries(cfg, cfg)[0]}
        status, _reason, _ = _merge_node_diffs(json.dumps(cfg), conf, per_node)
        assert status == "ok"


class TestHttpOnlyPluginNotCompared:
    def test_collect_pairs_omits_stream_for_http_only(self):
        c = _Client()
        c.http_meta["data_center"] = {"a": 1}
        pairs = legs.collect_pairs(c)
        assert "stream" not in pairs["data_center"]
