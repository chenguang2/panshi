"""fullstack-refactor-fullplatform B3 · BE-08 回归：page_size 统一 MAX_PAGE_SIZE 钳制。

AGENTS #54 既定标准：后端 `page_size` 上限一律 MAX_PAGE_SIZE=500，501 → 422。
曾漏挂 5 端点（裸 int 无上限，page_size=999999 可全量拉表）：
GET /clusters、GET /clusters/my、GET /clusters/{id}/nodes、
GET /clusters/{id}/upstreams、GET /upstreams。
"""

import uuid

import pytest

pytestmark = pytest.mark.asyncio


async def _create_cluster(client) -> int:
    suffix = uuid.uuid4().hex[:8]
    resp = client.post(
        "/api/v1/clusters", json={"name": f"ps-clamp-{suffix}", "display_name": "ps-clamp"}
    )
    assert resp.status_code in (200, 201), resp.text
    return resp.json()["id"]


async def test_clusters_page_size_501_rejected(global_engine_client):
    resp = global_engine_client.get("/api/v1/clusters", params={"page_size": 501})
    assert resp.status_code == 422, resp.text


async def test_my_clusters_page_size_501_rejected(global_engine_client):
    resp = global_engine_client.get("/api/v1/clusters/my", params={"page_size": 501})
    assert resp.status_code == 422, resp.text


async def test_cluster_nodes_page_size_501_rejected(global_engine_client):
    cid = await _create_cluster(global_engine_client)
    resp = global_engine_client.get(f"/api/v1/clusters/{cid}/nodes", params={"page_size": 501})
    assert resp.status_code == 422, resp.text


async def test_cluster_upstreams_page_size_501_rejected(global_engine_client):
    cid = await _create_cluster(global_engine_client)
    resp = global_engine_client.get(f"/api/v1/clusters/{cid}/upstreams", params={"page_size": 501})
    assert resp.status_code == 422, resp.text


async def test_all_upstreams_page_size_501_rejected(global_engine_client):
    resp = global_engine_client.get("/api/v1/upstreams", params={"page_size": 501})
    assert resp.status_code == 422, resp.text


async def test_page_size_500_still_legal(global_engine_client):
    """边界不收紧：500 仍是合法上限（前端卡片网格白名单依赖）。"""
    resp = global_engine_client.get("/api/v1/clusters", params={"page_size": 500})
    assert resp.status_code == 200, resp.text
