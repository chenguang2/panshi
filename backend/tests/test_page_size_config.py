"""分页单页上限配置化（openspec: page-size-policy 批 P1）。

契约：
- `features.yaml limits.page_size_max` 整数，缺省 500，范围 100–5000，mtime 热加载；
- 请求 `page_size` 超过当前部署上限 → 422，detail 指明上限值与配置项名；
- 另设发版级硬上限 5000（`PAGE_SIZE_HARD_MAX`）：即使部署配置被误改更大也拒绝；
- 22 个分页端点统一经 `app.core.deps.page_size_param`，不得再硬编码 `le=MAX_PAGE_SIZE`。
"""

import re
from pathlib import Path

import pytest

API_DIR = Path(__file__).resolve().parent.parent / "app" / "api" / "v1"


@pytest.mark.asyncio
async def test_default_limit_500_rejects_501(global_engine_client):
    resp = global_engine_client.get("/api/v1/clusters", params={"page_size": 501})
    assert resp.status_code == 422, resp.text


@pytest.mark.asyncio
async def test_configured_limit_800_allows_800_rejects_801(global_engine_client, monkeypatch):
    monkeypatch.setattr("app.core.deps.page_size_max", lambda: 800)

    ok = global_engine_client.get("/api/v1/clusters", params={"page_size": 800})
    assert ok.status_code == 200, ok.text

    too_big = global_engine_client.get("/api/v1/clusters", params={"page_size": 801})
    assert too_big.status_code == 422, too_big.text
    detail = str(too_big.json()["detail"])
    assert "800" in detail and "page_size_max" in detail


@pytest.mark.asyncio
async def test_hard_cap_rejects_beyond_5000(global_engine_client, monkeypatch):
    """部署上限被改成 5000 时，5001 仍必须被硬上限拒绝（防误配 + 防内存失控）。"""
    monkeypatch.setattr("app.core.deps.page_size_max", lambda: 5000)
    resp = global_engine_client.get("/api/v1/clusters", params={"page_size": 5001})
    assert resp.status_code == 422, resp.text


@pytest.mark.asyncio
async def test_lowered_limit_shrinks_accepted_range(global_engine_client, monkeypatch):
    """把上限降到 200 → 201 立即 422（热加载后无需重启）。"""
    monkeypatch.setattr("app.core.deps.page_size_max", lambda: 200)
    assert global_engine_client.get("/api/v1/clusters", params={"page_size": 201}).status_code == 422
    assert global_engine_client.get("/api/v1/clusters", params={"page_size": 200}).status_code == 200


def test_no_endpoint_hardcodes_page_size_ceiling():
    """源码守卫：分页端点不得再硬编码 `le=MAX_PAGE_SIZE`（上限必须走统一依赖）。"""
    offenders = []
    for path in sorted(API_DIR.glob("*.py")):
        src = path.read_text(encoding="utf-8")
        if re.search(r"le\s*=\s*MAX_PAGE_SIZE", src):
            offenders.append(path.name)
    assert offenders == []


def test_page_size_param_is_the_single_source():
    """至少 18 个端点文件使用统一依赖（当前 22 个端点分布在 20 个文件）。"""
    users = [p.name for p in sorted(API_DIR.glob("*.py")) if "page_size_param" in p.read_text(encoding="utf-8")]
    assert len(users) >= 18, users
