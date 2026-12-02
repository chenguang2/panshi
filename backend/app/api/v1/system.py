"""System-level endpoints (no auth required)."""

import asyncio
import csv
import io
import os
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse, Response
from openpyxl import Workbook
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import MAX_PAGE_SIZE
from app.core.database import get_db
from app.core.deps import get_current_admin_user, require_permission
from app.core.features import get_features, feature_enabled
from app.models.system import AuditLog
from app.models.user import User
from app.services.audit import log_audit

router = APIRouter(prefix="/system", tags=["system"])

# 导出任务登记（内存态；文件落 data/exports/，进程重启后失效）
_export_tasks: dict[str, dict] = {}
_EXPORT_TASKS_KEEP = 100  # P2-⑤：只增不减的内存驻留收口（5 万行 CSV 也曾常驻进程）


def _remember_export_task(task_id: str, entry: dict) -> None:
    """登记导出任务并按容量截断（保留最新 KEEP 条，淘汰最旧）。"""
    _export_tasks[task_id] = entry
    while len(_export_tasks) > _EXPORT_TASKS_KEEP:
        oldest = next(iter(_export_tasks))
        _export_tasks.pop(oldest)

# 审计归档留存目录（backend/data/archives/，运行时数据不入库）
_ARCHIVE_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))),
    "data",
    "archives",
)

# 审计导出/归档共用的 CSV 列头
_EXPORT_HEADERS = [
    "id",
    "created_at",
    "username",
    "action",
    "resource",
    "resource_id",
    "detail",
    "ip_address",
]


def _require_audit_feature():
    if not feature_enabled("audit_log"):
        raise HTTPException(status_code=404, detail="审计日志模块未启用")


def _parse_before(body: dict) -> datetime:
    """归档截止日期解析：before（不含当日）。"""
    raw = (body or {}).get("before")
    if not raw or not isinstance(raw, str):
        raise HTTPException(status_code=400, detail="before 为必填日期（YYYY-MM-DD）")
    try:
        return datetime.strptime(raw, "%Y-%m-%d")
    except ValueError:
        raise HTTPException(status_code=400, detail="before 格式应为 YYYY-MM-DD")


def _iso_z(dt: datetime | None) -> str | None:
    """datetime → ISO 8601 + 'Z'（UTC 标记），确保前端正确解析时区。"""
    return dt.isoformat() + "Z" if dt else None


# 公式注入危险前导字符：= + - @ 及制表符/回车换行（CSV/Excel 打开即公式执行面）
_FORMULA_LEAD_CHARS = ("=", "+", "-", "@", "\t", "\r", "\n")


def _sanitize_csv_cell(value: object) -> object:
    """公式注入中和：字符串单元格以危险前导字符开头时加 `'` 前缀。

    仅处理 str；数值/None 原样返回，数值列不受影响。
    """
    if isinstance(value, str) and value.startswith(_FORMULA_LEAD_CHARS):
        return "'" + value
    return value


def _audit_csv(rows: list[AuditLog]) -> str:
    """审计记录序列化为 CSV（与 /operations/export 同列头）。"""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(_EXPORT_HEADERS)
    for log in rows:
        writer.writerow(
            [
                _sanitize_csv_cell(v)
                for v in (
                    log.id,
                    log.created_at.isoformat() + "Z" if log.created_at else "",
                    log.username or "",
                    log.action or "",
                    log.resource or "",
                    log.resource_id if log.resource_id is not None else "",
                    log.detail or "",
                    log.ip_address or "",
                )
            ]
        )
    return buf.getvalue()


def _audit_xlsx(rows: list[AuditLog]) -> bytes:
    """审计记录序列化为真 xlsx（openpyxl；列头与 CSV 一致）。"""
    wb = Workbook()
    ws = wb.active
    if ws is None:
        ws = wb.create_sheet()
    ws.append(_EXPORT_HEADERS)
    for log in rows:
        ws.append(
            [
                _sanitize_csv_cell(v)
                for v in (
                    log.id,
                    log.created_at.isoformat() + "Z" if log.created_at else "",
                    log.username or "",
                    log.action or "",
                    log.resource or "",
                    log.resource_id if log.resource_id is not None else "",
                    log.detail or "",
                    log.ip_address or "",
                )
            ]
        )
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


@router.get("/features")
async def get_system_features():
    """Return the current deployment's feature configuration.

    This endpoint does NOT require authentication because the frontend
    needs it during bootstrap, before the user logs in.
    """
    return get_features()


# 操作大类归类（audit-log-list-console-restyle）：chips 七类的动词规则，与前端
# auditResourceRoutes 动词表同语义；稳定规则见 openspec change spec。
_CATEGORY_VERBS: dict[str, str] = {
    "batch_create": "create",
    "create": "create",
    "batch_delete": "delete",
    "history_delete": "delete",
    "cleanup": "delete",
    "delete": "delete",
    "rollback": "publish",
    "publish": "publish",
    "update": "update",
}


def _action_category(action: str) -> str:
    """action → 操作大类（chips 键）。凭据查看为独立类（legacy 动词在前 + 规范后缀两形态）。"""
    if action == "view_credential" or action.endswith("_credential"):
        return "credential"
    for suffix, cat in _CATEGORY_VERBS.items():
        if action == suffix or action.endswith("_" + suffix):
            return cat
    return "other"


# category → SQL 条件（与 _action_category 同规则；LIKE 后缀用 ESCAPE 抑制下划线通配，
# SQLite/PG 双方言安全）
def _category_condition(category: str):
    from sqlalchemy import not_, or_

    if category == "credential":
        return or_(AuditLog.action == "view_credential", AuditLog.action.like("%\\_credential", escape="\\"))
    if category == "other":
        # 其他 = 不落入任一具名大类（含 NULL action 的兜底行为：NULL 比较为 NULL，不入集）
        named = [_category_condition(c) for c in ("update", "create", "delete", "publish", "credential")]
        return not_(or_(*named))
    suffix = _CATEGORY_VERBS.get(category)
    if suffix is None:
        return None
    exact = AuditLog.action == suffix
    suffix_cond = AuditLog.action.like(f"%\\_{suffix}", escape="\\")
    if category == "delete":
        # history_delete / cleanup 亦属删除类
        return or_(
            exact,
            suffix_cond,
            AuditLog.action == "history_delete",
            AuditLog.action.like("%\\_history_delete", escape="\\"),
            AuditLog.action == "cleanup",
            AuditLog.action.like("%\\_cleanup", escape="\\"),
        )
    if category == "create":
        return or_(exact, suffix_cond, AuditLog.action == "batch_create", AuditLog.action.like("%\\_batch_create", escape="\\"))
    return or_(exact, suffix_cond)


@router.get("/operations")
async def list_recent_operations(
    request: Request,
    page: int = 1,
    page_size: int = Query(20, ge=1, le=MAX_PAGE_SIZE),
    user: str | None = None,
    action: str | None = None,
    resource: str | None = None,
    ip: str | None = None,
    keyword: str | None = None,
    start: str | None = None,
    end: str | None = None,
    category: str | None = None,
    db: AsyncSession = Depends(get_db),
    _guard=Depends(require_permission('audit_logs')),
):
    """审计日志分页查询（admin；feature audit_log 门控）。"""
    _require_audit_feature()
    stmt = select(AuditLog)
    if user:
        stmt = stmt.where(AuditLog.username == user)
    if action:
        stmt = stmt.where(AuditLog.action == action)
    if resource:
        stmt = stmt.where(AuditLog.resource == resource)
    if ip:
        stmt = stmt.where(AuditLog.ip_address == ip)
    # 操作大类（audit-log-list-console-restyle）：chips 点击即按动词大类服务端筛选
    if category:
        cond = _category_condition(category)
        if cond is not None:
            stmt = stmt.where(cond)
    # 关键字：detail 子串（不分大小写）；纯数字时 OR resource_id 精确（audit-log-ux-review-fixes 批 3）
    kw = (keyword or "").strip()
    if kw:
        cond = AuditLog.detail.ilike(f"%{kw}%")
        if kw.isdigit():
            cond = cond | (AuditLog.resource_id == int(kw))
        stmt = stmt.where(cond)
    try:
        if start:
            stmt = stmt.where(AuditLog.created_at >= datetime.fromisoformat(start))
        if end:
            stmt = stmt.where(AuditLog.created_at <= datetime.fromisoformat(end))
    except ValueError:
        raise HTTPException(status_code=400, detail="时间格式非法（ISO 格式）")

    total = (await db.execute(select(func.count()).select_from(stmt.subquery()))).scalar() or 0
    rows = (await db.execute(
        stmt.order_by(AuditLog.id.desc()).offset((max(page, 1) - 1) * page_size).limit(page_size)
    )).scalars().all()
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [
            {
                "id": log.id,
                "username": log.username,
                "action": log.action,
                "resource": log.resource,
                "resource_id": log.resource_id,
                "detail": log.detail,
                "ip_address": log.ip_address,
                "created_at": _iso_z(log.created_at),
            }
            for log in rows
        ],
    }


@router.get("/operations/action-counts")
async def operations_action_counts(
    user: str | None = None,
    resource: str | None = None,
    ip: str | None = None,
    keyword: str | None = None,
    start: str | None = None,
    end: str | None = None,
    db: AsyncSession = Depends(get_db),
    _guard=Depends(require_permission('audit_logs')),
):
    """操作大类计数（chips 权威计数，filter-architecture #85-④）。

    与列表业务筛选同口径（user/resource/ip/keyword/时间范围），不含操作大类自身——
    带 category 会使其余分区归零。归类在 Python 侧按动词后缀映射（方言无关）。
    """
    _require_audit_feature()
    stmt = select(AuditLog.action, func.count(AuditLog.id))
    if user:
        stmt = stmt.where(AuditLog.username == user)
    if resource:
        stmt = stmt.where(AuditLog.resource == resource)
    if ip:
        stmt = stmt.where(AuditLog.ip_address == ip)
    kw = (keyword or "").strip()
    if kw:
        cond = AuditLog.detail.ilike(f"%{kw}%")
        if kw.isdigit():
            cond = cond | (AuditLog.resource_id == int(kw))
        stmt = stmt.where(cond)
    try:
        if start:
            stmt = stmt.where(AuditLog.created_at >= datetime.fromisoformat(start))
        if end:
            stmt = stmt.where(AuditLog.created_at <= datetime.fromisoformat(end))
    except ValueError:
        raise HTTPException(status_code=400, detail="时间格式非法（ISO 格式）")

    counts = {"update": 0, "create": 0, "delete": 0, "publish": 0, "credential": 0, "other": 0}
    total = 0
    for action, n in (await db.execute(stmt.group_by(AuditLog.action))).all():
        counts[_action_category(action or "")] += n
        total += n
    return {"total": total, "counts": counts}


@router.get("/operations/meta")
async def operations_meta(
    db: AsyncSession = Depends(get_db),
    _guard=Depends(require_permission('audit_logs')),
):
    """筛选下拉动态选项（去重）+ 库内统计（总条数/最早记录，供归档决策参考）。"""
    _require_audit_feature()
    users = (await db.execute(select(AuditLog.username).distinct())).scalars().all()
    actions = (await db.execute(select(AuditLog.action).distinct())).scalars().all()
    resources = (await db.execute(select(AuditLog.resource).distinct())).scalars().all()
    ips = (await db.execute(select(AuditLog.ip_address).distinct())).scalars().all()
    total = (await db.execute(select(func.count(AuditLog.id)))).scalar() or 0
    oldest = (await db.execute(select(func.min(AuditLog.created_at)))).scalar()
    return {
        "users": sorted(u for u in users if u),
        "actions": sorted(a for a in actions if a),
        "resources": sorted(r for r in resources if r),
        "ips": sorted(i for i in ips if i),
        "total": total,
        "oldest": _iso_z(oldest),
    }


@router.post("/operations/export")
async def operations_export(
    body: dict,
    db: AsyncSession = Depends(get_db),
    _guard=Depends(require_permission('audit_logs')),
):
    """导出过滤后的审计日志为 CSV（≤50000 行同步生成）。"""
    _require_audit_feature()
    fmt = (body or {}).get("format", "csv")
    if fmt not in ("csv", "xlsx"):
        raise HTTPException(status_code=400, detail="format 仅支持 csv / xlsx")

    stmt = select(AuditLog)
    for field, column in (
        ("user", AuditLog.username),
        ("action", AuditLog.action),
        ("resource", AuditLog.resource),
        ("ip", AuditLog.ip_address),
    ):
        v = (body or {}).get(field)
        if v:
            stmt = stmt.where(column == v)
    # 操作大类（audit-log-list-console-restyle）：导出与列表 chips 筛选同口径
    cat = (body or {}).get("category")
    if cat:
        cond = _category_condition(str(cat))
        if cond is not None:
            stmt = stmt.where(cond)
    # 时间范围与列表口径一致（批 2：导出范围感知——UI 明示「导出当前筛选结果 N 条」必须含日期过滤）
    try:
        start = (body or {}).get("start")
        end = (body or {}).get("end")
        if start:
            stmt = stmt.where(AuditLog.created_at >= datetime.fromisoformat(start))
        if end:
            stmt = stmt.where(AuditLog.created_at <= datetime.fromisoformat(end))
    except ValueError:
        raise HTTPException(status_code=400, detail="时间格式非法（ISO 格式）")

    rows = (await db.execute(stmt.order_by(AuditLog.id.desc()).limit(50000))).scalars().all()

    task_id = uuid.uuid4().hex
    if fmt == "csv":
        content: str | bytes = _audit_csv(rows)
    else:
        # BE-05：xlsx 构建（上限 5 万行）卸载线程，避免阻塞事件循环
        content = await asyncio.to_thread(_audit_xlsx, rows)
    _remember_export_task(task_id, {"status": "ready", "format": fmt, "content": content})
    return {"task_id": task_id, "status": "ready", "rows": len(rows)}


@router.post("/operations/archive/preview")
async def archive_preview(
    body: dict,
    db: AsyncSession = Depends(get_db),
    _guard=Depends(require_permission('audit_logs')),
):
    """归档预览（只读）：统计 before（不含当日）之前的记录数与时间范围。"""
    _require_audit_feature()
    before = _parse_before(body)
    cond = AuditLog.created_at < before
    count = (await db.execute(select(func.count(AuditLog.id)).where(cond))).scalar() or 0
    oldest = (await db.execute(select(func.min(AuditLog.created_at)).where(cond))).scalar()
    newest = (await db.execute(select(func.max(AuditLog.created_at)).where(cond))).scalar()
    return {
        "count": count,
        "oldest": _iso_z(oldest),
        "newest": _iso_z(newest),
    }


@router.post("/operations/archive")
async def archive_operations(
    body: dict,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission('audit_logs')),
):
    """手动归档清理（B 方案）：先落 CSV 存档（服务端留存 + 可下载），再删除到期记录。

    清理动作本身写一条 tombstone 审计（与删除同事务），审计链可解释、不静默。
    """
    _require_audit_feature()
    before = _parse_before(body)
    rows = (
        (await db.execute(select(AuditLog).where(AuditLog.created_at < before).order_by(AuditLog.id)))
        .scalars()
        .all()
    )
    if not rows:
        return {"archived": 0}

    oldest, newest = rows[0].created_at, rows[-1].created_at
    # BE-05：CSV 构建与落盘卸载线程（行数可达归档上限）
    content = await asyncio.to_thread(_audit_csv, rows)

    os.makedirs(_ARCHIVE_DIR, exist_ok=True)
    # 文件名时间戳用本地时间（2026-10-30 用户裁决）：与界面「归档于」、用户墙上时钟一致，不再是 UTC
    filename = f"audit_archive_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"

    def _write_archive() -> None:
        with open(os.path.join(_ARCHIVE_DIR, filename), "w", encoding="utf-8-sig", newline="") as f:
            f.write(content)

    await asyncio.to_thread(_write_archive)

    task_id = uuid.uuid4().hex
    _remember_export_task(task_id, {"status": "ready", "format": "csv", "content": content})

    detail = (
        f"归档清理 {len(rows)} 条审计记录（{oldest.isoformat()} ~ {newest.isoformat()}），"
        f"截止 {before.strftime('%Y-%m-%d')}，存档 {filename}"
    )
    # 复用审计 Hook 骨架（若挂载）合并为单条 tombstone；与删除同事务提交
    skeleton = getattr(request.state, "audit", None)
    log_audit(
        db,
        user=current_user,
        action="archive",
        resource="audit_logs",
        detail=detail,
        audit_obj=skeleton,
    )

    for log in rows:
        await db.delete(log)
    await db.commit()

    return {"archived": len(rows), "task_id": task_id, "file": filename}


@router.get("/operations/archives")
async def list_audit_archives(_guard=Depends(require_permission('audit_logs'))):
    """归档历史（audit-log-ux-review-fixes 批 3）：列出服务端留存的存档文件，供再次下载。"""
    _require_audit_feature()
    items = []
    if os.path.isdir(_ARCHIVE_DIR):
        for name in os.listdir(_ARCHIVE_DIR):
            # data/archives/ 为共享目录（数据库归档/备份等他模块文件同目录）——只认审计归档命名
            if not name.startswith("audit_archive_") or not name.endswith(".csv"):
                continue
            path = os.path.join(_ARCHIVE_DIR, name)
            if not os.path.isfile(path):
                continue
            items.append(
                {
                    "filename": name,
                    "size": os.path.getsize(path),
                    # 全站时间约定：naive UTC（前端 parseBackendDate 按无后缀=UTC 解析、Asia/Shanghai 展示）。
                    # fromtimestamp 本地时区墙上时间曾致显示 +8h 漂移（2026-10-30 用户实测）
                    "created_at": datetime.fromtimestamp(os.path.getmtime(path), tz=timezone.utc)
                    .replace(tzinfo=None)
                    .isoformat(),
                }
            )
    items.sort(key=lambda x: x["filename"], reverse=True)  # 时间戳命名：文件名倒序 = 时间倒序
    return {"total": len(items), "items": items}


@router.get("/operations/archives/{filename}/download")
async def download_audit_archive(filename: str, _guard=Depends(require_permission('audit_logs'))):
    """下载历史存档（blob + Authorization；文件名白名单校验拒绝路径穿越）。"""
    _require_audit_feature()
    safe_name = os.path.basename(filename)
    # 白名单：仅审计归档命名（共享目录防越界下载他模块文件）
    if safe_name != filename or not safe_name.startswith("audit_archive_") or not safe_name.endswith(".csv"):
        raise HTTPException(status_code=404, detail="存档文件不存在")
    path = os.path.join(_ARCHIVE_DIR, safe_name)
    if not os.path.isfile(path):
        raise HTTPException(status_code=404, detail="存档文件不存在")
    with open(path, "r", encoding="utf-8-sig") as f:
        content = f.read()
    # utf-8-sig 读取会剥掉 BOM → 下载响应补回：Excel 依赖 BOM 识别 UTF-8，缺则双击打开汉字乱码
    # （与 operations_export_download 同款守卫）
    if not content.startswith("﻿"):
        content = "﻿" + content
    return PlainTextResponse(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{safe_name}"'},
    )


@router.get("/operations/export/{task_id}")
async def operations_export_status(task_id: str, _guard=Depends(get_current_admin_user)):
    _require_audit_feature()
    task = _export_tasks.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="导出任务不存在")
    return {"task_id": task_id, "status": task["status"], "format": task["format"]}


@router.get("/operations/export/{task_id}/download")
async def operations_export_download(task_id: str, _guard=Depends(get_current_admin_user)):
    _require_audit_feature()
    task = _export_tasks.get(task_id)
    if not task or task["status"] != "ready":
        raise HTTPException(status_code=404, detail="导出任务不存在或未就绪")
    content = task["content"]
    if task["format"] == "csv":
        if isinstance(content, str) and not content.startswith("﻿"):
            # BOM：Excel 依赖它识别 UTF-8（与前端 exportToCsv 同约定），否则双击打开中文乱码
            content = "﻿" + content
        return PlainTextResponse(
            content=content,
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="audit-log.{task["format"]}"'},
        )
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="audit-log.{task["format"]}"'},
    )
