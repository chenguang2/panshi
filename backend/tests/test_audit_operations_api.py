"""审计日志查询 API（Phase 3）：过滤分页 / meta / 导出（audit-log-ui spec）。

- GET /api/v1/system/operations：支持 user/action/resource/时间范围过滤 + 分页 + total
- GET /api/v1/system/operations/meta：下拉选项动态加载（users/actions/resources）+ total/oldest 库内统计
- POST /api/v1/system/operations/export：CSV 导出（task_id → ready → download）
- POST /api/v1/system/operations/archive/preview：归档预览（截止日期前的条数统计，只读）
- POST /api/v1/system/operations/archive：手动归档清理（先落 CSV 存档 → 删除 → tombstone 审计）
- feature flag audit_log=false → 404
"""

import pytest
from sqlalchemy import delete, select
from datetime import datetime

from app.models.system import AuditLog


def _dated_rows():
    return [
        dict(action="route_create", resource="route", resource_id=1, username="admin", user_id=1,
             created_at=datetime(2025, 1, 10, 3, 0, 0)),
        dict(action="route_delete", resource="route", resource_id=2, username="op", user_id=2,
             created_at=datetime(2025, 3, 20, 5, 0, 0)),
        dict(action="cluster_update", resource="cluster", resource_id=3, username="admin", user_id=1,
             created_at=datetime(2026, 6, 1, 9, 0, 0)),
    ]


async def _seed_default(session_factory):
    """播种默认审计日志数据。"""
    async with session_factory() as s:
        s.add_all([
            AuditLog(action="route_create", resource="route", resource_id=1,
                     username="admin", user_id=1, detail="新增路由 /a/*", ip_address="10.0.0.1"),
            AuditLog(action="route_delete", resource="route", resource_id=2,
                     username="op", user_id=2, detail="删除路由 /b/*", ip_address="10.0.0.2"),
            AuditLog(action="cluster_update", resource="cluster", resource_id=3,
                     username="admin", user_id=1, detail="更新集群 x", ip_address="10.0.0.1"),
        ])
        await s.commit()


async def _seed_dated(session_factory, rows):
    """清掉预置记录后播种带显式时间的数据（归档测试要求时间可控）。"""
    async with session_factory() as s:
        await s.execute(delete(AuditLog))
        for r in rows:
            s.add(AuditLog(**r))
        await s.commit()


def _patch_features(monkeypatch, feature_on=True):
    """Monkeypatch features 模块的 get_features 函数。"""
    import app.core.features as features_mod
    monkeypatch.setattr(
        features_mod,
        "get_features",
        lambda: {"features": {"audit_log": feature_on}, "enabled_plugins": [], "concurrency": {}},
    )


@pytest.mark.asyncio
async def test_operations_filters_and_pagination(async_authed_client, isolated_session, monkeypatch):
    await _seed_default(isolated_session)
    _patch_features(monkeypatch)

    c = async_authed_client
    r = await c.get("/api/v1/system/operations", params={"resource": "route", "page": 1, "page_size": 1})
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["total"] == 2
    assert len(data["items"]) == 1
    assert set(data["items"][0]) >= {"id", "username", "action", "resource", "resource_id", "detail", "ip_address", "created_at"}

    r2 = await c.get("/api/v1/system/operations", params={"user": "op"})
    assert r2.json()["total"] == 1
    assert r2.json()["items"][0]["username"] == "op"


@pytest.mark.asyncio
async def test_operations_accepts_max_page_size(async_authed_client, isolated_session, monkeypatch):
    """page_size=500 被接受且响应回显 500（手动 clamp 200 时代会缩水到 200）。"""
    await _seed_default(isolated_session)
    _patch_features(monkeypatch)

    c = async_authed_client
    r = await c.get("/api/v1/system/operations", params={"page": 1, "page_size": 500})
    assert r.status_code == 200, r.text
    assert r.json()["page_size"] == 500  # 不缩水


@pytest.mark.asyncio
async def test_operations_rejects_page_size_over_max(async_authed_client, isolated_session, monkeypatch):
    """page_size=501 → 422（手动 clamp 时代无校验，返回 200）。"""
    await _seed_default(isolated_session)
    _patch_features(monkeypatch)

    c = async_authed_client
    r = await c.get("/api/v1/system/operations", params={"page": 1, "page_size": 501})
    assert r.status_code == 422, r.text


@pytest.mark.asyncio
async def test_operations_meta(async_authed_client, isolated_session, monkeypatch):
    await _seed_default(isolated_session)
    _patch_features(monkeypatch)

    c = async_authed_client
    r = await c.get("/api/v1/system/operations/meta")
    assert r.status_code == 200
    meta = r.json()
    assert set(meta["users"]) == {"admin", "op"}
    assert set(meta["resources"]) == {"route", "cluster"}
    assert "route_create" in meta["actions"]
    # audit-log-ux-review-fixes 批 2：meta 增 ips（distinct 非空 IP）
    assert set(meta["ips"]) == {"10.0.0.1", "10.0.0.2"}


@pytest.mark.asyncio
async def test_export_csv_flow(async_authed_client, isolated_session, monkeypatch):
    await _seed_default(isolated_session)
    _patch_features(monkeypatch)

    c = async_authed_client
    r = await c.post("/api/v1/system/operations/export", json={"format": "csv"})
    assert r.status_code == 200, r.text
    task_id = r.json()["task_id"]

    st = await c.get(f"/api/v1/system/operations/export/{task_id}")
    assert st.json()["status"] == "ready"

    dl = await c.get(f"/api/v1/system/operations/export/{task_id}/download")
    assert dl.status_code == 200
    # BOM：Excel 双击打开 CSV 需要它识别 UTF-8，否则中文乱码（与前端 exportToCsv 同约定）
    assert dl.text.startswith("\ufeff")
    body = dl.text
    assert "route_create" in body and "新增路由 /a/*" in body


@pytest.mark.asyncio
async def test_export_xlsx_is_real_xlsx(async_authed_client, isolated_session, monkeypatch):
    """xlsx 导出必须真 Excel（zip 包 PK 签名），而非改名的 CSV 文本。"""
    await _seed_dated(isolated_session, _dated_rows())
    _patch_features(monkeypatch)

    c = async_authed_client
    r = await c.post("/api/v1/system/operations/export", json={"format": "xlsx"})
    assert r.status_code == 200, r.text
    dl = await c.get(f"/api/v1/system/operations/export/{r.json()['task_id']}/download")
    assert dl.status_code == 200
    assert dl.content[:2] == b"PK"
    assert "spreadsheetml" in dl.headers["content-type"]


@pytest.mark.asyncio
async def test_feature_flag_off_returns_404(async_authed_client, isolated_session, monkeypatch):
    """features.audit_log=false → 端点 404（flag 最高优先级，含 admin）。"""
    await _seed_default(isolated_session)
    _patch_features(monkeypatch, feature_on=False)

    c = async_authed_client
    for path in (
        "/api/v1/system/operations",
        "/api/v1/system/operations/meta",
        "/api/v1/system/operations/archives",
    ):
        r = await c.get(path)
        assert r.status_code == 404, path
    r = await c.post("/api/v1/system/operations/export", json={"format": "csv"})
    assert r.status_code == 404
    for path in ("/api/v1/system/operations/archive/preview", "/api/v1/system/operations/archive"):
        r = await c.post(path, json={"before": "2025-01-01"})
        assert r.status_code == 404, path


@pytest.mark.asyncio
async def test_meta_includes_total_and_oldest(async_authed_client, isolated_session, monkeypatch):
    """meta 返回库内总条数与最早记录时间（D：用量提示）。"""
    await _seed_dated(isolated_session, _dated_rows())
    _patch_features(monkeypatch)

    c = async_authed_client
    r = await c.get("/api/v1/system/operations/meta")
    assert r.status_code == 200
    meta = r.json()
    assert meta["total"] == 3
    assert meta["oldest"] == "2025-01-10T03:00:00Z"  # _iso_z 契约（UTC + Z 后缀）


@pytest.mark.asyncio
async def test_archive_preview_counts(async_authed_client, isolated_session, monkeypatch):
    """归档预览：只读统计截止日期前（不含当日）的条数与时间范围。"""
    await _seed_dated(isolated_session, _dated_rows())
    _patch_features(monkeypatch)

    c = async_authed_client
    r = await c.post("/api/v1/system/operations/archive/preview", json={"before": "2025-06-01"})
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["count"] == 2
    assert data["oldest"] == "2025-01-10T03:00:00Z"  # _iso_z 契约（UTC + Z 后缀）
    assert data["newest"] == "2025-03-20T05:00:00Z"  # _iso_z 契约（UTC + Z 后缀）

    r2 = await c.post("/api/v1/system/operations/archive/preview", json={"before": "2000-01-01"})
    assert r2.status_code == 200
    assert r2.json()["count"] == 0


@pytest.mark.asyncio
async def test_archive_deletes_and_keeps_tombstone(async_authed_client, isolated_session, monkeypatch, tmp_path):
    """归档执行：CSV 落盘 + 可下载 → 删除到期记录 → 写 tombstone 审计（审计链不断）。"""
    monkeypatch.setattr("app.api.v1.system._ARCHIVE_DIR", str(tmp_path))
    await _seed_dated(isolated_session, _dated_rows())
    _patch_features(monkeypatch)

    c = async_authed_client
    r = await c.post("/api/v1/system/operations/archive", json={"before": "2025-06-01"})
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["archived"] == 2
    assert data["task_id"]

    # 复用导出下载通道取回存档
    dl = await c.get(f"/api/v1/system/operations/export/{data['task_id']}/download")
    assert dl.status_code == 200
    assert "route_create" in dl.text and "route_delete" in dl.text
    assert "cluster_update" not in dl.text

    # 库内只剩幸存记录 + tombstone（action=archive，resource=audit_logs）
    async with isolated_session() as s:
        remaining = (await s.execute(select(AuditLog))).scalars().all()
    actions = sorted(x.action for x in remaining)
    assert actions == ["archive", "cluster_update"]
    tomb = next(x for x in remaining if x.action == "archive")
    assert tomb.resource == "audit_logs"
    assert "2 条" in (tomb.detail or "")

    # 服务端留存归档文件；文件名时间戳为本地时间（2026-10-30 用户裁决：与界面「归档于」一致，不再是 UTC）
    files = list(tmp_path.glob("audit_archive_*.csv"))
    assert len(files) == 1
    from datetime import datetime as _dt

    ts = _dt.strptime(files[0].name, "audit_archive_%Y%m%d_%H%M%S.csv")
    now_local = _dt.now()
    assert abs((now_local - ts).total_seconds()) < 10, f"文件名时间应≈本地当前时间: {files[0].name} vs {now_local}"


@pytest.mark.asyncio
async def test_archive_zero_count_no_file(async_authed_client, isolated_session, monkeypatch, tmp_path):
    """无可归档记录：返回 archived=0，不生成存档文件、不建下载任务。"""
    monkeypatch.setattr("app.api.v1.system._ARCHIVE_DIR", str(tmp_path))
    await _seed_dated(isolated_session, _dated_rows())
    _patch_features(monkeypatch)

    c = async_authed_client
    r = await c.post("/api/v1/system/operations/archive", json={"before": "2000-01-01"})
    assert r.status_code == 200, r.text
    assert r.json()["archived"] == 0
    assert "task_id" not in r.json()
    assert list(tmp_path.glob("*.csv")) == []


@pytest.mark.asyncio
async def test_archive_rejects_bad_date(async_authed_client, isolated_session, monkeypatch):
    """before 非法日期 → 400。"""
    await _seed_dated(isolated_session, _dated_rows())
    _patch_features(monkeypatch)

    c = async_authed_client
    r = await c.post("/api/v1/system/operations/archive", json={"before": "abc"})
    assert r.status_code == 400
    r2 = await c.post("/api/v1/system/operations/archive/preview", json={})
    assert r2.status_code == 400


# ── B2-NEW-09：审计导出公式注入中和 ─────────────────────────────────────
# 真实缺陷（2026-10-01 审计）：_audit_csv / _audit_xlsx（api/v1/system.py）逐字段
# 原样写入，未对前导 = + - @ 做任何中和。detail/ip_address 含用户可控内容
# （审计 detail 带资源名、ip_address 来自请求头），Excel 双击打开即公式执行面。
# 修复（2026-10-01）：`_sanitize_csv_cell` 对危险前导字符串加 `'` 前缀，
# 两条导出路径共用；xfail(strict=True) 标记已随修复摘除。

_FORMULA_LEADS = ["=", "+", "-", "@"]


def _parse_download_csv(text: str) -> list[list[str]]:
    import csv as _csv
    import io as _io

    return list(_csv.reader(_io.StringIO(text.lstrip("﻿"))))


def _danger_detail(lead: str) -> str:
    return f"{lead}1+1|cmd|' /etc/passwd"


def _assert_neutralized(cell: str) -> None:
    assert not cell.startswith(("=", "+", "-", "@", "\t")), (
        f"公式注入未中和：单元格原样以危险前导字符开头 {cell!r}"
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("lead", _FORMULA_LEADS)
async def test_export_csv_neutralizes_formula_injection(
    async_authed_client, isolated_session, monkeypatch, lead
):
    async with isolated_session() as s:
        await s.execute(delete(AuditLog))
        s.add(AuditLog(
            action="route_create", resource="route", resource_id=1,
            username="admin", user_id=1,
            detail=_danger_detail(lead),
            ip_address=f"{lead}HYPERLINK(\"http://evil\",\"x\")",
        ))
        await s.commit()
    _patch_features(monkeypatch)

    c = async_authed_client
    r = await c.post("/api/v1/system/operations/export", json={"format": "csv"})
    assert r.status_code == 200, r.text
    dl = await c.get(f"/api/v1/system/operations/export/{r.json()['task_id']}/download")
    assert dl.status_code == 200

    rows = _parse_download_csv(dl.text)
    assert len(rows) == 2, "应恰为表头 + 1 条记录（导出链路本身须正常）"
    detail_cell = rows[1][6]
    ip_cell = rows[1][7]
    assert _danger_detail(lead).strip("'") not in detail_cell or not detail_cell.startswith(lead), (
        "detail 列必须中和"
    )
    _assert_neutralized(detail_cell)
    _assert_neutralized(ip_cell)


@pytest.mark.asyncio
async def test_export_xlsx_neutralizes_formula_injection(
    async_authed_client, isolated_session, monkeypatch
):
    from io import BytesIO

    from openpyxl import load_workbook

    async with isolated_session() as s:
        await s.execute(delete(AuditLog))
        for lead in _FORMULA_LEADS:
            s.add(AuditLog(
                action="route_create", resource="route", resource_id=1,
                username="admin", user_id=1,
                detail=_danger_detail(lead),
            ))
        await s.commit()
    _patch_features(monkeypatch)

    c = async_authed_client
    r = await c.post("/api/v1/system/operations/export", json={"format": "xlsx"})
    assert r.status_code == 200, r.text
    dl = await c.get(f"/api/v1/system/operations/export/{r.json()['task_id']}/download")
    assert dl.status_code == 200

    wb = load_workbook(BytesIO(dl.content))
    ws = wb.active or wb.create_sheet()
    for row in ws.iter_rows(min_row=2, values_only=True):
        _assert_neutralized(row[6])


# ── audit-log-ux-review-fixes 批 3：IP/keyword 筛选 + 归档历史 ──


@pytest.mark.asyncio
async def test_list_filters_by_ip(async_authed_client, isolated_session, monkeypatch):
    await _seed_default(isolated_session)
    _patch_features(monkeypatch)

    c = async_authed_client
    r = await c.get("/api/v1/system/operations", params={"ip": "10.0.0.2"})
    assert r.status_code == 200
    data = r.json()
    assert data["total"] == 1
    assert data["items"][0]["ip_address"] == "10.0.0.2"


@pytest.mark.asyncio
async def test_list_keyword_matches_detail(async_authed_client, isolated_session, monkeypatch):
    await _seed_default(isolated_session)
    _patch_features(monkeypatch)

    c = async_authed_client
    r = await c.get("/api/v1/system/operations", params={"keyword": "路由"})
    assert r.status_code == 200
    assert r.json()["total"] == 2  # 新增路由 /a/* + 删除路由 /b/*


@pytest.mark.asyncio
async def test_list_keyword_pure_number_matches_resource_id(async_authed_client, isolated_session, monkeypatch):
    """纯数字 keyword：detail 子串 OR resource_id 精确（design §5-3 裁决）。"""
    await _seed_default(isolated_session)
    _patch_features(monkeypatch)

    c = async_authed_client
    r = await c.get("/api/v1/system/operations", params={"keyword": "3"})
    assert r.status_code == 200
    data = r.json()
    assert data["total"] == 1
    assert data["items"][0]["resource_id"] == 3


@pytest.mark.asyncio
async def test_archives_list_and_download(async_authed_client, isolated_session, monkeypatch, tmp_path):
    await _seed_default(isolated_session)
    _patch_features(monkeypatch)
    import app.api.v1.system as system_mod

    monkeypatch.setattr(system_mod, "_ARCHIVE_DIR", str(tmp_path))
    (tmp_path / "audit_archive_20261028_180501.csv").write_text("a,b\n1,2", encoding="utf-8-sig")
    (tmp_path / "audit_archive_20260930_090012.csv").write_text("a,b\n3,4", encoding="utf-8-sig")
    # 共享目录干扰项（实测 data/archives/ 还存放数据库归档等他模块文件，2026-10-29 真实 UI 验收发现）
    (tmp_path / "schema.json").write_text("{}", encoding="utf-8")
    (tmp_path / "panshi-backup-20261027-121915.zip").write_text("zip", encoding="utf-8")
    (tmp_path / "other_export.csv").write_text("x", encoding="utf-8")

    c = async_authed_client
    r = await c.get("/api/v1/system/operations/archives")
    assert r.status_code == 200
    items = r.json()["items"]
    assert [i["filename"] for i in items] == [
        "audit_archive_20261028_180501.csv",
        "audit_archive_20260930_090012.csv",
    ]  # 只列审计归档（audit_archive_*.csv），共享目录内他模块文件不出现
    assert items[0]["size"] > 0
    # created_at 必须 naive UTC（全站约定 #26）：钉 mtime=2026-10-28T10:50:01Z → 原样返回（无时区后缀）；
    # 曾用 fromtimestamp 本地墙上时间（CST +8）致前端按 UTC 解析再 +8 显示漂移 16h（2026-10-30 用户实测）
    import os as _os

    fixed = 1793184601.0  # 2026-10-28T10:50:01Z
    _os.utime(tmp_path / "audit_archive_20261028_180501.csv", (fixed, fixed))
    r1b = await c.get("/api/v1/system/operations/archives")
    assert r1b.json()["items"][0]["created_at"] == "2026-10-28T10:50:01"

    r2 = await c.get("/api/v1/system/operations/archives/audit_archive_20261028_180501.csv/download")
    assert r2.status_code == 200
    assert "a,b" in r2.text
    # BOM 必须保留（utf-8-sig 落盘 → 读取时被剥 → 下载响应须补回）：Excel 依赖它识别 UTF-8，
    # 缺 BOM 双击打开汉字乱码（2026-10-30 用户实测）
    assert r2.text.startswith("﻿")
    assert r2.headers["content-disposition"].startswith("attachment")

    assert (await c.get("/api/v1/system/operations/archives/missing.csv/download")).status_code == 404
    # 路径穿越拒绝
    r4 = await c.get("/api/v1/system/operations/archives/..%2Fsecret.csv/download")
    assert r4.status_code in (404, 422)


# ── 操作大类聚合与 category 筛选（audit-log-list-console-restyle：chips 权威计数）──────────


def _action_category_rows():
    """动词大类归类的边界种子：含 batch_create / batch_delete / archive（归「其他」非删除）等形态。"""
    rows = []
    catalog = [
        ("upstream_update", "upstream"),
        ("route_update", "route"),
        ("route_create", "route"),
        ("route_batch_create", "route"),
        ("route_delete", "route"),
        ("node_batch_delete", "node"),
        ("route_publish", "route"),
        ("view_credential", "relay_gateway"),
        ("archive", "audit_logs"),
    ]
    for i, (action, resource) in enumerate(catalog):
        rows.append(dict(action=action, resource=resource, resource_id=i + 1, username="admin", user_id=1,
                         created_at=datetime(2025, 1, 10, 3, i, 0)))
    return rows


@pytest.mark.asyncio
async def test_action_counts_categories(async_authed_client, isolated_session, monkeypatch):
    """GET /operations/action-counts：全库 GROUP BY action 后按动词后缀归七类（chips 权威计数）。

    归类钉点：archive 归「其他」而非删除；batch_create 归「创建」；batch_delete 归「删除」；
    view_credential 归「凭据查看」。
    """
    await _seed_dated(isolated_session, _action_category_rows())
    _patch_features(monkeypatch)

    c = async_authed_client
    r = await c.get("/api/v1/system/operations/action-counts")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["total"] == 9
    assert body["counts"] == {
        "update": 2,
        "create": 2,
        "delete": 2,
        "publish": 1,
        "credential": 1,
        "other": 1,  # archive
    }


@pytest.mark.asyncio
async def test_action_counts_respects_other_filters(async_authed_client, isolated_session, monkeypatch):
    """action-counts 与列表业务筛选同口径（resource 过滤生效、不含 category 自身）。"""
    await _seed_dated(isolated_session, _action_category_rows())
    _patch_features(monkeypatch)

    c = async_authed_client
    r = await c.get("/api/v1/system/operations/action-counts", params={"resource": "route"})
    assert r.status_code == 200, r.text
    body = r.json()
    # resource=route 过滤后仅 5 行（upstream/node/relay_gateway/audit_logs 的行被排除）
    assert body["total"] == 5
    assert body["counts"] == {"update": 1, "create": 2, "delete": 1, "publish": 1, "credential": 0, "other": 0}


@pytest.mark.asyncio
async def test_operations_category_filter(async_authed_client, isolated_session, monkeypatch):
    """GET /operations?category=…：chips 点击即按大类服务端筛选。"""
    await _seed_dated(isolated_session, _action_category_rows())
    _patch_features(monkeypatch)

    c = async_authed_client
    for category, expected in (
        ("delete", {"route_delete", "node_batch_delete"}),
        ("create", {"route_create", "route_batch_create"}),
        ("update", {"upstream_update", "route_update"}),
        ("publish", {"route_publish"}),
        ("credential", {"view_credential"}),
        ("other", {"archive"}),
    ):
        r = await c.get("/api/v1/system/operations", params={"category": category})
        assert r.status_code == 200, (category, r.text)
        actions = {item["action"] for item in r.json()["items"]}
        assert actions == expected, category

    # 空大类参数 = 不过滤（全部 9 条）
    r_all = await c.get("/api/v1/system/operations", params={"category": ""})
    assert r_all.json()["total"] == 9
