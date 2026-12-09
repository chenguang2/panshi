"""plugin-metadata-dual-legs 端点接线回归（真实 HTTP 端点 → 两条腿都被调用）。

背景（2026-12-09 用户真机发布报错）：编排服务单测全绿，但发布端点漏 import
``plugin_metadata_legs`` → ``NameError``，只有走真实端点才暴露。本文件守住
「端点 → 编排 → 两条腿」这条接线，避免同类漏接再次静默通过。
"""

from unittest.mock import MagicMock, patch

import pytest
from sqlalchemy import select

from app.models.cluster import Cluster, Node
from app.services.edge_client import EdgeClient


async def _seed_cluster_and_node(db, ip: str = "10.0.0.11", port: int = 16620) -> None:
    if await db.get(Cluster, 1) is None:
        db.add(Cluster(id=1, name="dual-leg", status=1))
        await db.commit()
    if (await db.execute(select(Node).where(Node.cluster_id == 1))).scalars().first() is None:
        db.add(Node(id=1, cluster_id=1, ip=ip, service_port=80,
                    management_port=port, edge_path="/work/edge", status=1))
        await db.commit()


class TestPublishEndpointDualLegs:
    @pytest.mark.asyncio
    async def test_publish_calls_http_and_stream_legs(self, async_authed_client, isolated_session):
        async with isolated_session() as s:
            await _seed_cluster_and_node(s)

        # 建元数据（log_process = 两腿插件）
        created = await async_authed_client.post(
            "/api/v1/clusters/1/plugin-metadata",
            params={"plugin_name": "log_process"},
            json={"logs": {"logs/process.log": {"formats": ["${uri}"]}}},
        )
        assert created.status_code in (200, 201), created.text

        http_write = MagicMock(return_value={"ok": True})
        stream_write = MagicMock(return_value={"ok": True})
        http_reload = MagicMock(return_value={"ok": True})
        stream_reload = MagicMock(return_value={"ok": True})

        with (
            patch.object(EdgeClient, "create_plugin_metadata", http_write),
            patch.object(EdgeClient, "create_plugin_metadata_stream", stream_write),
            patch.object(EdgeClient, "reload_plugins", http_reload),
            patch.object(EdgeClient, "reload_plugins_stream", stream_reload),
            patch("app.services.edge_sync.get_edge_logger", return_value=MagicMock()),
        ):
            resp = await async_authed_client.post(
                "/api/v1/clusters/1/plugin-metadata/log_process/publish", json=None
            )

        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body["status"] == "ok", body
        http_write.assert_called_once()
        stream_write.assert_called_once()
        http_reload.assert_called_once()
        stream_reload.assert_called_once()

    @pytest.mark.asyncio
    async def test_http_only_plugin_skips_stream_leg(self, async_authed_client, isolated_session):
        async with isolated_session() as s:
            await _seed_cluster_and_node(s, ip="10.0.0.12")

        created = await async_authed_client.post(
            "/api/v1/clusters/1/plugin-metadata",
            params={"plugin_name": "data_center"},
            json={"k": "v"},
        )
        assert created.status_code in (200, 201), created.text

        stream_write = MagicMock(return_value={"ok": True})
        stream_reload = MagicMock(return_value={"ok": True})
        with (
            patch.object(EdgeClient, "create_plugin_metadata", MagicMock(return_value={"ok": True})),
            patch.object(EdgeClient, "create_plugin_metadata_stream", stream_write),
            patch.object(EdgeClient, "reload_plugins", MagicMock(return_value={"ok": True})),
            patch.object(EdgeClient, "reload_plugins_stream", stream_reload),
            patch("app.services.edge_sync.get_edge_logger", return_value=MagicMock()),
        ):
            resp = await async_authed_client.post(
                "/api/v1/clusters/1/plugin-metadata/data_center/publish", json=None
            )

        assert resp.status_code == 200, resp.text
        stream_write.assert_not_called()
        stream_reload.assert_not_called()
