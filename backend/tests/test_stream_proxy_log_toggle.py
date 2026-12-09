"""stream-proxy-log-toggle：四层代理生成日志开关（候选载荷 / 导入 / 回滚 / 迁移）。"""

import json
from types import SimpleNamespace

import pytest

from app.models.cluster import StreamProxy
from app.services.publish_preview import _build_stream_proxy_candidate


def _proxy(**kw):
    base = dict(
        id=1, edge_uuid="u1", cluster_id=1, name="p1", description=None,
        listen_port=9000, load_balance="weighted_roundrobin", hash_on=None, key=None,
        scheme="tcp", targets=json.dumps([{"target": "10.0.0.1:80", "weight": 100}]),
        timeout=None, keepalive_pool=None, checks=None, retries=None, retry_timeout=None,
        remote_addr=None, sni=None, ref_node_id=None, proxy_type="normal",
        dns_config=None, status=1, current_version=None, log_enabled=0,
    )
    base.update(kw)
    return StreamProxy(**base)


class TestCandidatePlugins:
    @pytest.mark.asyncio
    async def test_log_enabled_adds_log_process_plugin(self):
        _, edge = await _build_stream_proxy_candidate(None, _proxy(log_enabled=1))
        assert edge["plugins"] == {"log_process": {"logs": ["logs/process.stream.log"]}}

    @pytest.mark.asyncio
    async def test_log_disabled_sends_no_plugins(self):
        _, edge = await _build_stream_proxy_candidate(None, _proxy(log_enabled=0))
        assert "plugins" not in edge

    @pytest.mark.asyncio
    async def test_log_null_treated_as_disabled(self):
        _, edge = await _build_stream_proxy_candidate(None, _proxy(log_enabled=None))
        assert "plugins" not in edge


class TestEdgeImportLogFlag:
    def _import(self, plugins: dict) -> dict:
        from app.services.edge_import_service import EdgeImportService

        svc = EdgeImportService.__new__(EdgeImportService)  # 跳过 __init__（无网络/无会话）
        svc.cluster_id = 1
        edge_stream = {
            "id": "edge-1", "name": "s1", "server_port": 9000,
            "upstream": {"nodes": {"10.0.0.1:80": 100}, "type": "roundrobin", "scheme": "tcp"},
            "plugins": plugins,
        }
        return svc.convert_stream_proxy(edge_stream)["stream_proxy"]

    def test_import_with_log_process_sets_flag(self):
        data = self._import({"log_process": {"logs": ["logs/process.stream.log"]}})
        assert data["log_enabled"] == 1

    def test_import_without_log_process_flag_zero(self):
        data = self._import({})
        assert data["log_enabled"] == 0


class TestRollbackRestoresLogFlag:
    def test_restore_common_restores_log_enabled(self):
        from app.services.edge_sync import restore_stream_proxy_common

        target = SimpleNamespace(name="old", load_balance="x", scheme="tcp", remote_addr=None,
                                 sni=None, status=1, log_enabled=0, targets=None, timeout=None,
                                 keepalive_pool=None)
        restore_stream_proxy_common(target, {"name": "old", "log_enabled": 1})
        assert target.log_enabled == 1


class TestColumnMigration:
    def test_log_enabled_registered(self):
        from app.core.migrate import COLUMN_MIGRATIONS

        assert ("ps_stream_proxy", "log_enabled", "INTEGER DEFAULT 0") in COLUMN_MIGRATIONS
