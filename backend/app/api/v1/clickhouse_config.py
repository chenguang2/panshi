"""ClickHouse 连接配置管理 API（openspec: add-clickhouse-config-page）。

- 命名连接 CRUD + 激活切换，存储于 backend/clickhouse.yaml（与 clickhouse_client 共享路径/失效）。
- 密码一律 Fernet 密文落盘（password_enc，密钥与 db_config 同源）；API 永不回显；编辑留空=保留。
- 写操作成功后统一 clickhouse_client.invalidate()：指标查询免重启即时生效；并写审计。
- 权限：路由级登录 + clickhouse_config 资源权限（无 feature 开关，约定 #19 双端注册）。
"""

import asyncio
import logging
import secrets
from datetime import datetime
from typing import Optional

logger = logging.getLogger(__name__)

import yaml
from clickhouse_driver import Client
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.db_config import decrypt_password, encrypt_password
from app.core.deps import get_current_user, require_permission
from app.models.user import User
from app.services import clickhouse_client as ch
from app.services import metrics_schema
from app.services.audit import enrich_audit

router = APIRouter(
    prefix="/clickhouse",
    tags=["clickhouse-config"],
    dependencies=[Depends(get_current_user), Depends(require_permission("clickhouse_config"))],
)


class ConnIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    host: str = Field(min_length=1, max_length=255)
    port: int = Field(default=9000, ge=1, le=65535)
    database: str = Field(default="esapm_metrics", max_length=128)
    user: str = Field(default="default", max_length=128)
    password: Optional[str] = Field(default=None, max_length=512)
    connect_timeout: int = Field(default=5, ge=1, le=60)
    id: Optional[str] = None  # 仅 test 端点用：密码留空时取该已存连接的密码


class ActivateIn(BaseModel):
    id: str


class TestSavedIn(BaseModel):
    password: Optional[str] = Field(default=None, max_length=512)


# ── 文件读写（归一化为 {active, connections[]}；password_enc 密文形态） ──

_FIELDS = ("name", "host", "port", "database", "user", "connect_timeout")


def _read_struct() -> dict:
    p = ch._CONFIG_PATH
    if not p.exists():
        p = ch._LEGACY_CONFIG_PATH
    if not p.exists():
        return {"active": None, "connections": []}
    try:
        raw = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    except Exception:
        return {"active": None, "connections": []}
    if not isinstance(raw, dict):
        return {"active": None, "connections": []}

    conns = raw.get("connections")
    if isinstance(conns, list) and conns:
        out = []
        for c in conns:
            if not isinstance(c, dict):
                continue
            c = dict(c)
            # 旧明文键迁移：读入即转密文（写盘在下次保存时自然完成）
            if c.get("password") is not None and not c.get("password_enc"):
                c["password_enc"] = encrypt_password(str(c.pop("password")))
            elif "password" in c:
                c.pop("password")
            out.append(c)
        active = raw.get("active")
        if not any(c.get("id") == active for c in out):
            active = out[0].get("id") if out else None
        return {"active": active, "connections": out}

    # 旧单连接明文格式 → 归一化为一条"默认"连接
    if "host" in raw:
        conn = {"id": "ck_default", "name": "默认"}
        for k in _FIELDS[1:]:
            if raw.get(k) is not None:
                conn[k] = raw[k]
        if raw.get("password"):
            conn["password_enc"] = encrypt_password(str(raw["password"]))
        return {"active": "ck_default", "connections": [conn]}
    return {"active": None, "connections": []}


def _write_struct(struct: dict) -> None:
    data = {"active": struct.get("active"),
            "connections": [{k: v for k, v in c.items() if v is not None} for c in struct["connections"]]}
    ch._CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    ch._CONFIG_PATH.write_text("# ClickHouse 连接配置（由「监控 → ClickHouse 配置」页维护）\n"
                               + yaml.safe_dump(data, allow_unicode=True, sort_keys=False),
                               encoding="utf-8")


def _public(conn: dict, active_id: Optional[str]) -> dict:
    item = {"id": conn.get("id"), "is_active": conn.get("id") == active_id,
            "password_set": bool(conn.get("password_enc")),
            "last_test_ok": conn.get("last_test_ok"),
            "last_test_at": conn.get("last_test_at"),
            "last_test_error": conn.get("last_test_error")}
    item.update({k: conn.get(k) for k in _FIELDS})
    return item


def _find(struct: dict, cid: str) -> dict:
    conn = next((c for c in struct["connections"] if c.get("id") == cid), None)
    if conn is None:
        raise HTTPException(status_code=404, detail="连接不存在")
    return conn


def _ensure_name_unique(struct: dict, name: str, exclude_id: Optional[str] = None) -> None:
    """连接名称唯一（trim 后精确比对）；update 排除自身。存量重名不强制处理。"""
    n = (name or "").strip()
    for c in struct["connections"]:
        if c.get("id") != exclude_id and (c.get("name") or "").strip() == n:
            raise HTTPException(status_code=400, detail=f"连接名称「{n}」已存在")


def _translate_test_error(exc: Exception, host: str, port: int, database: str,
                          connect_timeout: int) -> tuple[str, str]:
    """试连失败转译：返回 (中文主文案+排查建议, 驱动原始输出)。未命中模式透传原文。"""
    raw = str(exc) or exc.__class__.__name__
    low = raw.lower()
    if "connection refused" in low:
        msg = (f"连接被拒绝：{host}:{port} 无服务监听。请确认 ClickHouse 已启动、"
               f"端口为 native TCP 端口（默认 9000，非 HTTP 8123）、防火墙已放行")
    elif "authentication failed" in low or "password is incorrect" in low \
            or "no user with such name" in low:
        msg = f"认证失败：用户名或密码不正确（或该用户无权限访问 {database}）"
    elif "database" in low and "does not exist" in low:
        msg = f"数据库 {database} 不存在：请确认库名，或连接后查看可用库"
    elif "name or service not known" in low or "getaddrinfo" in low \
            or "name does not resolve" in low or "no address associated" in low:
        msg = f"无法解析主机 {host}：请检查主机名拼写与 DNS 配置"
    elif "timed out" in low or "timeout" in low:
        msg = f"连接超时（{connect_timeout}s）：网络不通、路由不可达或服务无响应"
    else:
        return raw, raw
    return msg, raw


def _record_test_result(struct: dict, conn: dict, result: dict) -> None:
    """测试留痕：只写操作元数据，不动连接参数、不动缓存（规格「测试不落盘」新语义）。"""
    ok = bool(result.get("ok"))
    conn["last_test_ok"] = ok
    conn["last_test_at"] = datetime.utcnow().isoformat()
    conn["last_test_error"] = None if ok else (result.get("error") or "")[:200]
    _write_struct(struct)


def _with_test_trace(result: dict, conn: dict) -> dict:
    result["last_test_ok"] = conn.get("last_test_ok")
    result["last_test_at"] = conn.get("last_test_at")
    return result


async def _try_connect(host: str, port: int, database: str, user: str,
                       password: str, connect_timeout: int) -> dict:
    def _run() -> dict:
        client = None
        try:
            # clickhouse-driver Client 构造即建连；SELECT 1 验证可用性
            client = Client(host=host, port=port, database=database, user=user,
                            password=password, connect_timeout=connect_timeout,
                            settings={"connect_timeout": connect_timeout})
            client.execute("SELECT 1")
            # 校验指标表结构（clickhouse-test-diagnostics）：连接成功但无指标表必须判失败，
            # 避免「测试成功、指标页却查不了」再次发生
            table_rows = client.execute(
                "SELECT name FROM system.tables WHERE database = currentDatabase()"
            )
            names = {r[0] for r in (table_rows or []) if r and r[0]}
            shard_count = 1
            if {"metrics_samples_distributed", "metrics_indexes_distributed"} <= names:
                try:
                    cluster_rows = client.execute(
                        "SELECT count(DISTINCT shard_num) FROM system.clusters"
                    )
                    if cluster_rows and cluster_rows[0] and cluster_rows[0][0]:
                        shard_count = int(cluster_rows[0][0])
                except Exception:
                    shard_count = 1
            schema = metrics_schema.classify_tables(names, shard_count)
            if schema.kind == "unknown":
                preview = ", ".join(sorted(names)[:20]) or "（空库）"
                return {
                    "ok": False,
                    "error": (
                        f"连接成功，但数据库 {database} 中未检测到指标表："
                        "需要 OTel 表（otel_metrics_gauge、otel_metrics_sum）"
                        "或 metrics_* 表（metrics_samples、metrics_indexes）"
                    ),
                    "error_detail": f"现有表：{preview}",
                    "detected_schema": "unknown",
                }
            return {
                "ok": True,
                "error": None,
                "error_detail": None,
                "detected_schema": schema.kind,
            }
        except Exception as exc:
            msg, raw = _translate_test_error(exc, host, port, database, connect_timeout)
            return {"ok": False, "error": msg, "error_detail": raw, "detected_schema": None}
        finally:
            if client is not None:
                try:
                    client.disconnect()
                except Exception:
                    logger.debug("ClickHouse 连接关闭失败（忽略）", exc_info=True)

    return await asyncio.to_thread(_run)


# ── 端点 ─────────────────────────────────────────────────────────────

@router.get("/connections")
async def list_connections():
    struct = _read_struct()
    return {"active": struct["active"],
            "items": [_public(c, struct["active"]) for c in struct["connections"]]}


@router.post("/connections")
async def create_connection(
    body: ConnIn,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    struct = _read_struct()
    cid = "ck_" + secrets.token_hex(4)
    _ensure_name_unique(struct, body.name)
    conn = {"id": cid, **{k: getattr(body, k) for k in _FIELDS}}
    if body.password:
        conn["password_enc"] = encrypt_password(body.password)
    struct["connections"].append(conn)
    if not struct.get("active"):
        struct["active"] = cid  # 首条自动激活
    _write_struct(struct)
    ch.invalidate()
    enrich_audit(request, resource_id=cid, detail=f"新建 ClickHouse 连接「{body.name}」{body.host}:{body.port}")
    await db.commit()
    return _public(conn, struct["active"])


@router.post("/connections/test")
async def test_connection_form(body: ConnIn):
    """未保存表单试连（不失效）。密码留空且带已存 id 时用已存密码并留痕；全新表单不留痕。"""
    password = body.password or ""
    stored = None
    struct = None
    if not password and body.id:
        struct = _read_struct()
        stored = next((c for c in struct["connections"] if c.get("id") == body.id), None)
        if stored and stored.get("password_enc"):
            password = decrypt_password(stored["password_enc"])
    result = await _try_connect(body.host, body.port, body.database, body.user,
                                password, body.connect_timeout)
    if stored is not None:
        _record_test_result(struct, stored, result)
        result = _with_test_trace(result, stored)
    return result


@router.put("/connections/{conn_id}")
async def update_connection(
    conn_id: str,
    body: ConnIn,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    struct = _read_struct()
    conn = _find(struct, conn_id)
    _ensure_name_unique(struct, body.name, exclude_id=conn_id)
    for k in _FIELDS:
        conn[k] = getattr(body, k)
    if body.password:  # 留空=保留原密码
        conn["password_enc"] = encrypt_password(body.password)
    _write_struct(struct)
    ch.invalidate()
    enrich_audit(request, resource_id=conn_id, detail=f"更新 ClickHouse 连接「{body.name}」{body.host}:{body.port}")
    await db.commit()
    return _public(conn, struct["active"])


@router.delete("/connections/{conn_id}")
async def delete_connection(
    conn_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    struct = _read_struct()
    conn = _find(struct, conn_id)
    if struct.get("active") == conn_id:
        raise HTTPException(status_code=400, detail="当前激活连接不可删除，请先切换到其他连接")
    struct["connections"].remove(conn)
    _write_struct(struct)
    ch.invalidate()
    enrich_audit(request, resource_id=conn_id, detail=f"删除 ClickHouse 连接「{conn.get('name')}」")
    await db.commit()
    return {"ok": True}


@router.post("/activate")
async def activate_connection(
    body: ActivateIn,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    struct = _read_struct()
    conn = _find(struct, body.id)
    struct["active"] = body.id
    _write_struct(struct)
    ch.invalidate()
    enrich_audit(request, resource_id=body.id,
                 detail=f"激活 ClickHouse 连接「{conn.get('name')}」{conn.get('host')}:{conn.get('port')}")
    await db.commit()
    return {"ok": True, "active": body.id}


@router.post("/connections/{conn_id}/test")
async def test_connection_saved(conn_id: str, body: TestSavedIn | None = None):
    """按已存连接试连（body.password 非空可临时覆盖）。结果作为操作元数据留痕（参数不动、缓存不失效）。"""
    struct = _read_struct()
    conn = _find(struct, conn_id)
    password = ""
    if body and body.password:
        password = body.password
    elif conn.get("password_enc"):
        password = decrypt_password(conn["password_enc"])
        if not password:
            result = {"ok": False, "error": "密码无法解密（加密密钥可能已轮换），请编辑该连接重新录入密码",
                      "error_detail": None}
            _record_test_result(struct, conn, result)
            return _with_test_trace(result, conn)
    result = await _try_connect(conn.get("host", "127.0.0.1"), int(conn.get("port", 9000)),
                                conn.get("database", "esapm_metrics"), conn.get("user", "default"),
                                password, int(conn.get("connect_timeout", 5)))
    _record_test_result(struct, conn, result)
    return _with_test_trace(result, conn)
