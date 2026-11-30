"""用户管理状态计数聚合端点（user-list-console-restyle：chips 权威计数 + 页头角色徽标）。

- GET /api/v1/admin/users/status-counts：keyword/role 与列表业务筛选同口径、
  不含 status 自身（chips 自身入参会使其余分区归零，同 /routes/status-counts 约定）；
- 返回五计数：total / enabled / disabled（chips 行）+ admin / user（页头角色徽标）。
"""
import pytest


async def _create(client, username: str, *, status: int = 1, role: str = "user") -> None:
    r = await client.post(
        "/api/v1/admin/users",
        json={"username": username, "password": "pass1234", "status": status, "role": role},
    )
    assert r.status_code == 201, r.text


@pytest.mark.asyncio
async def test_status_counts_basic(async_authed_client):
    """全量口径：total/enabled/disabled（chips）+ admin/user（页头徽标）。

    隔离库含种子 admin（role=admin, status=1），叠加 3 个新建用户后：
    total=4, enabled=3, disabled=1, admin=2, user=2。
    """
    await _create(async_authed_client, "cnt-on-a")
    await _create(async_authed_client, "cnt-on-b", role="admin")
    await _create(async_authed_client, "cnt-off", status=0)

    r = await async_authed_client.get("/api/v1/admin/users/status-counts")
    assert r.status_code == 200, r.text
    assert r.json() == {
        "total": 4,
        "enabled": 3,
        "disabled": 1,
        "admin": 2,
        "user": 2,
    }


@pytest.mark.asyncio
async def test_status_counts_respects_role_filter(async_authed_client):
    """role 业务筛选同口径：admin 计数只含种子管理员，角色徽标随之。"""
    await _create(async_authed_client, "cnt-on-a")
    await _create(async_authed_client, "cnt-off", status=0)

    r = await async_authed_client.get(
        "/api/v1/admin/users/status-counts", params={"role": "user"}
    )
    assert r.status_code == 200, r.text
    assert r.json() == {
        "total": 2,
        "enabled": 1,
        "disabled": 1,
        "admin": 0,
        "user": 2,
    }


@pytest.mark.asyncio
async def test_status_counts_respects_keyword_filter(async_authed_client):
    """keyword 同口径：只统计用户名命中的子集（cnt-on-a；other-on/admin 不含 cnt）。"""
    await _create(async_authed_client, "cnt-on-a")
    await _create(async_authed_client, "other-on")

    r = await async_authed_client.get(
        "/api/v1/admin/users/status-counts", params={"keyword": "cnt"}
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["total"] == 1
    assert body["enabled"] == 1
    assert body["disabled"] == 0
    assert body["admin"] == 0
    assert body["user"] == 1
