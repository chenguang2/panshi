"""节点任务状态计数聚合端点（node-task-list-console-restyle：状态 chips 权威计数 + 页头徽标）。

- GET /api/v1/node-tasks/status-counts：与列表业务筛选同口径（q/cluster_id/group_name/
  task_type/created_from/created_to）、不含 status 自身（chips 自身入参会使其余分区归零）；
- 返回 8 态计数 + clusters（去重集群数，页头徽标「N 涉及集群」）。
"""
import pytest
from sqlalchemy import select

from app.models.cluster import Cluster
from app.models.node_task import NodeTask


async def _seed_cluster(session, cluster_id, name="test", group_name=None):
    if await session.get(Cluster, cluster_id) is None:
        session.add(Cluster(id=cluster_id, name=name, display_name=name, group_name=group_name))
        await session.commit()


async def _seed_task(session, *, status="success", cluster_id=1, task_type="cmd_exec"):
    task = NodeTask(
        cluster_id=cluster_id,
        task_type=task_type,
        status=status,
        total_nodes=1,
        success_nodes=1 if status == "success" else 0,
    )
    task.set_params({"cmd": "ls"})
    session.add(task)
    await session.commit()
    return task.id


@pytest.mark.asyncio
async def test_status_counts_eight_states(async_authed_client, isolated_session):
    """全量口径：8 态计数 + clusters 涉及集群数（种子 admin 权限覆盖全局路由）。"""
    async with isolated_session() as s:
        await _seed_cluster(s, 1, "test")
        await _seed_cluster(s, 2, "jd")
        for status in ("success", "running", "partial", "failed", "pending", "cancelled", "skipped"):
            await _seed_task(s, status=status, cluster_id=1 if status in ("success", "running", "pending") else 2)

    c = async_authed_client
    r = await c.get("/api/v1/node-tasks/status-counts")
    assert r.status_code == 200, r.text
    assert r.json() == {
        "total": 7,
        "pending": 1,
        "running": 1,
        "success": 1,
        "partial": 1,
        "failed": 1,
        "cancelled": 1,
        "skipped": 1,
        "clusters": 2,
    }


@pytest.mark.asyncio
async def test_status_counts_respects_filters(async_authed_client, isolated_session):
    """cluster_id / task_type 同口径过滤；clusters 随过滤收缩；不含 status 自身。"""
    async with isolated_session() as s:
        await _seed_cluster(s, 1, "test")
        await _seed_cluster(s, 2, "jd")
        await _seed_task(s, status="success", cluster_id=1, task_type="cmd_exec")
        await _seed_task(s, status="failed", cluster_id=2, task_type="start")
        await _seed_task(s, status="running", cluster_id=1, task_type="start")

    c = async_authed_client
    r = await c.get("/api/v1/node-tasks/status-counts", params={"cluster_id": 1})
    assert r.status_code == 200, r.text
    assert r.json()["total"] == 2
    assert r.json()["clusters"] == 1
    assert r.json()["running"] == 1
    assert r.json()["failed"] == 0  # cluster 2 的失败任务被过滤

    r2 = await c.get("/api/v1/node-tasks/status-counts", params={"task_type": "start"})
    assert r2.json()["total"] == 2
    assert r2.json()["success"] == 0


@pytest.mark.asyncio
async def test_status_counts_group_filter(async_authed_client, isolated_session):
    """group_name 过滤（含 __ung__ 未分组）与列表同口径。

    用独立集群 ID（11/12）：同会话跨用例数据串扰（conftest 已知事项）下，
    前两用例已占用 cluster 1/2 且无分组。
    """
    async with isolated_session() as s:
        await _seed_cluster(s, 11, "g1", group_name="生产")
        await _seed_cluster(s, 12, "g2")
        await _seed_task(s, status="success", cluster_id=11)
        await _seed_task(s, status="failed", cluster_id=12)

    c = async_authed_client
    r = await c.get("/api/v1/node-tasks/status-counts", params={"group_name": "生产"})
    assert r.json()["total"] == 1
    assert r.json()["clusters"] == 1

    r2 = await c.get("/api/v1/node-tasks/status-counts", params={"group_name": "__ung__"})
    assert r2.json()["total"] >= 1
    assert r2.json()["failed"] >= 1
