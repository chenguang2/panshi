"""fullstack-refactor-fullplatform B3 · BE-01 回归。

cluster_install 曾有 5 个端点在发起外部 IO（ansible SSE 流 / SSH）前未结束事务：
审计骨架写锁横跨分钟级 IO → 并发写 `database is locked`（可伪装 401/500），
且 get_db finally 回滚 → 审计行永不落库（#29 同型事故，install-openresty:354
已有先例修复）。本文件钉死：**IO 执行瞬间 db.in_transaction() is False**。
范式：tests/test_static_resource_publish_persistence.py / tests/test_relay_health.py。
"""

import pytest

from app.models.cluster import Cluster, Node


async def _seed_node(test_db, *, ip="10.2.0.9", openresty_path="/data/openresty"):
    cluster = Cluster(name="install-commit-cluster", display_name="装机提交集群", status=1)
    test_db.add(cluster)
    await test_db.commit()
    node = Node(
        cluster_id=cluster.id,
        ip=ip,
        service_port=80,
        management_port=9180,
        edge_path="/edge",
        openresty_path=openresty_path,
        status=1,
    )
    test_db.add(node)
    await test_db.commit()
    return cluster, node


def _patch_stream(monkeypatch, seen, test_db):
    async def fake_stream(*args, **kwargs):
        seen["in_transaction"] = test_db.in_transaction()
        yield 'data: {"line": "x"}\n\n'

    monkeypatch.setattr("app.api.v1.cluster_install._run_ansible_stream", fake_stream)


async def _consume(resp):
    async for _ in resp.body_iterator:
        break


@pytest.mark.asyncio
async def test_associate_new_openresty_commits_before_stream(test_db, monkeypatch):
    from app.api.v1 import cluster_install as ci

    cluster, node = await _seed_node(test_db)
    seen = {}
    _patch_stream(monkeypatch, seen, test_db)
    resp = await ci.associate_new_openresty_stream(cluster.id, node.id, db=test_db)
    await _consume(resp)
    assert seen["in_transaction"] is False, "associate 流启动仍持读事务（BE-01）"


@pytest.mark.asyncio
async def test_edge_pack_add_commits_before_stream(test_db, monkeypatch):
    from app.api.v1 import cluster_install as ci

    cluster, node = await _seed_node(test_db)
    seen = {}
    _patch_stream(monkeypatch, seen, test_db)
    resp = await ci.edge_pack_add_stream(
        cluster.id, node.id, body=ci.EdgePackAddRequest(pack_file="pack.tar.gz"), db=test_db
    )
    await _consume(resp)
    assert seen["in_transaction"] is False, "edge-pack-add 流启动仍持读事务（BE-01）"


@pytest.mark.asyncio
async def test_edge_pack_rebase_commits_before_stream(test_db, monkeypatch):
    from app.api.v1 import cluster_install as ci

    cluster, node = await _seed_node(test_db)
    seen = {}
    _patch_stream(monkeypatch, seen, test_db)
    resp = await ci.edge_pack_rebase_stream(
        cluster.id, node.id, body=ci.EdgePackRebaseRequest(version="v1"), db=test_db
    )
    await _consume(resp)
    assert seen["in_transaction"] is False, "edge-pack-rebase 流启动仍持读事务（BE-01）"


@pytest.mark.asyncio
async def test_install_edge_commits_before_stream(test_db, monkeypatch):
    from app.api.v1 import cluster_install as ci

    cluster, node = await _seed_node(test_db)
    seen = {}
    _patch_stream(monkeypatch, seen, test_db)
    resp = await ci.install_edge_stream(
        cluster.id, node.id, body=ci.InstallEdgeRequest(prefix="/data/openresty"), db=test_db
    )
    await _consume(resp)
    assert seen["in_transaction"] is False, "install-edge 流启动仍持读事务（BE-01）"


@pytest.mark.asyncio
async def test_cancel_install_commits_before_ssh(test_db, monkeypatch):
    from app.api.v1 import cluster_install as ci

    cluster, node = await _seed_node(test_db)

    class FakeProc:
        pid = 4321
        returncode = None

        def terminate(self):
            pass

        async def wait(self):
            return 0

    ci._install_proc_registry[node.id] = FakeProc()
    seen = {}

    async def fake_ssh_run(*args, **kwargs):
        seen["in_transaction"] = test_db.in_transaction()
        return 1, "", ""

    monkeypatch.setattr(ci, "_ssh_run", fake_ssh_run)
    try:
        await ci.cancel_install(cluster.id, node.id, db=test_db)
    finally:
        ci._install_proc_registry.pop(node.id, None)
    assert seen["in_transaction"] is False, "cancel SSH 执行仍持读事务（BE-01）"
