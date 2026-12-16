"""metadata-leg-error-surfacing：腿失败类型化 + Edge HTML 错误页转译 + 逐节点明细呈现。

背景（2026-12-15 上海局实测）：插件元数据 log_process 发布的 stream 腿打到
未启用 stream 模式的节点（61.22 nginx.conf 注释了 nginx_stream.conf include，
stream monitor sock 不存在），Edge 返回 500 + HTML 错误页；腿失败被
plugin_metadata_legs 包装成 RuntimeError 且消息塞入整页 HTML，而
publish_to_nodes 只捕 EdgeConnectionError/EdgeAPIError → RuntimeError 逃逸为
整请求 500「服务器内部错误」，用户裁决的「任一腿失败即整体失败并标注腿名」
逐节点明细语义完全没有呈现。
"""
import asyncio
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from app.services import plugin_metadata_legs as legs
from app.services.edge_client import EdgeAPIError, EdgeClient
from app.services.edge_sync import publish_to_nodes


class _StreamFailClient:
    """HTTP 腿成功、stream 腿抛 EdgeAPIError（500 + HTML 错误页消息）。"""

    def create_plugin_metadata(self, name, data):
        return {"ok": True}

    def create_plugin_metadata_stream(self, name, data):
        raise EdgeAPIError(
            500, "Edge 管理面返回 HTML 错误页——常见于该节点未启用对应功能（如 stream 模式未开启）或管理面异常"
        )


class TestTypedLegError:
    def test_stream_failure_raises_typed_error(self):
        with pytest.raises(legs.MetadataLegError) as ei:
            legs.publish(_StreamFailClient(), "log_process", {})
        assert "stream 腿失败" in str(ei.value)
        # 兼容既有 RuntimeError 捕获方（其他调用侧可能按 RuntimeError 处理）
        assert isinstance(ei.value, RuntimeError)

    def test_delete_failure_typed_too(self):
        class _C:
            def delete_plugin_metadata(self, name):
                return {"ok": True}

            def delete_plugin_metadata_stream(self, name):
                raise EdgeAPIError(500, "x")

        with pytest.raises(legs.MetadataLegError) as ei:
            legs.delete(_C(), "log_process")
        assert "stream 腿删除失败" in str(ei.value)


class _Client:
    """EdgeClient(1, node_ip=..., node_port=...) 直连形态；httpx 调用由测试 patch。"""

    def __new__(cls):
        return EdgeClient(1, node_ip="10.0.0.1", node_port=16620)


class TestEdgeClientHtmlFallback:
    def _pin_relay_off(self, monkeypatch) -> None:
        from app.services import relay_registry

        monkeypatch.setattr(relay_registry, "relay_enabled", lambda: False)

    def test_html_error_page_translated_concise(self, monkeypatch):
        self._pin_relay_off(monkeypatch)
        resp = MagicMock(status_code=500, text="<!DOCTYPE html><html><h1>An error occurred.</h1></html>")
        with patch("httpx.put", return_value=resp):
            with pytest.raises(EdgeAPIError) as ei:
                _Client()._request("PUT", "/edge/admin/plugin_metadata/log_process", {})
        msg = str(ei.value)
        assert "HTML 错误页" in msg
        assert "未启用对应功能" in msg
        assert "<!DOCTYPE" not in msg


class TestPublishToNodesSurfacing:
    def _pin_relay_off(self, monkeypatch) -> None:
        from app.services import relay_registry

        monkeypatch.setattr(relay_registry, "relay_enabled", lambda: False)

    def test_metadata_leg_error_recorded_as_per_node_failure(self, monkeypatch):
        self._pin_relay_off(monkeypatch)
        node = SimpleNamespace(ip="10.1.1.1", management_port=16620)

        def publish_fn(client):
            raise legs.MetadataLegError(
                "stream 腿失败：Edge API error 500: Edge 管理面返回 HTML 错误页——常见于该节点未启用对应功能"
            )

        results, ok, fail = asyncio.run(publish_to_nodes(1, [node], {}, publish_fn))
        assert fail == 1
        assert results[0]["status"] == "failed"
        assert "stream 腿失败" in results[0]["error"]
