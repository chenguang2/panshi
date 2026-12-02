import asyncio
import logging
import os
from contextlib import asynccontextmanager, suppress
from contextvars import ContextVar
from logging.handlers import RotatingFileHandler
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request, status

_log_dir = Path(__file__).resolve().parent.parent / "logs"
_log_dir.mkdir(exist_ok=True)

# 请求关联 ID（optimization-audit 批次 C）：审计/排障日志经 [request_id] 字段
# 串联同一请求，响应头 X-Request-ID 可与 app.log 互查；请求上下文外为 "-"。
_request_id_var: ContextVar[str] = ContextVar("request_id", default="-")


class _RequestIdLogFilter(logging.Filter):
    """把当前请求 ID 注入每条日志记录。"""

    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = _request_id_var.get()
        return True


# INFO 级 + 滚动（10MB×5）：此前 WARNING 级导致运行期 INFO 日志全部丢弃，排障只能靠复现。
_log_handler = RotatingFileHandler(
    _log_dir / "app.log", maxBytes=10 * 1024 * 1024, backupCount=5, encoding="utf-8"
)
_log_handler.setFormatter(
    logging.Formatter(
        "%(asctime)s [%(levelname)s] [%(request_id)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
)
_log_handler.addFilter(_RequestIdLogFilter())
logging.basicConfig(level=logging.INFO, handlers=[_log_handler])
# INFO 级下过噪的第三方库黑名单（httpx/httpcore：EdgeClient 每次 Edge API 调用都会产生请求行日志）
for _noisy_logger in ("httpx", "httpcore"):
    logging.getLogger(_noisy_logger).setLevel(logging.WARNING)
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.gzip import GZipMiddleware

from app.api.v1 import api_router, feature_routers
from app.core.database import init_db, close_db, AsyncSessionLocal
from app.core.seed import seed_data
from app.core.features import load_features, feature_enabled

# Load deployment feature configuration before the app starts.
# This ensures validation errors surface early (crash on import).
load_features()


async def _relay_refresh_loop(interval: float | None = None) -> None:
    """按 TTL 兜底重载中继路由快照（覆盖非端点改动）。

    快照派生自 relay_gateways / ps_cluster.region_code / ps_node：端点 CRUD 已显式
    `refresh_routing()`，但导入/还原、切换活动数据库等改动没有触发点，而同步读取方
    （run_playbook 跳板注入、EdgeClient）不判 TTL，故需周期性唤醒 ensure_fresh()。
    """
    from app.services import relay_registry

    period = relay_registry.TTL_SECONDS if interval is None else interval
    while True:
        await asyncio.sleep(period)
        try:
            await relay_registry.ensure_fresh()
        except Exception:  # noqa: BLE001 - 兜底任务不得因单次失败而退出
            logging.getLogger(__name__).exception("relay 路由快照周期刷新失败")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 生产环境 Edge 通道密钥守卫（缺失/仍为源码默认值时拒绝启动，非 production 无感）
    from app.services.edge_client import ensure_edge_secrets_configured

    ensure_edge_secrets_configured()
    await init_db()
    async with AsyncSessionLocal() as session:
        await seed_data(session)
    # ssl-version-orphan-purge：清掉历史遗留的 ssl 孤儿版本（早于所属证书创建时间的
    # 快照——id 复用「改嫁」的遗留数据；uapm 案例根因）。幂等，无孤儿时零删除。
    try:
        from app.services.ssl_version_cleanup import purge_orphan_ssl_versions

        async with AsyncSessionLocal() as session:
            await purge_orphan_ssl_versions(session)
    except Exception:  # noqa: BLE001 - 启动期卫生操作，失败不阻断启动
        logging.getLogger(__name__).warning("ssl 孤儿版本清理失败", exc_info=True)
    from app.services.node_task_service import recover_interrupted_tasks
    await recover_interrupted_tasks()
    # 统计口径回填（openspec node-task-ux-optimization D2）：历史任务 total_nodes
    # 可能与子项漂移（列表出现「2/1 成功」）。幂等，无脏数据时零修正。
    try:
        from app.services.node_task_service import backfill_task_stats

        await backfill_task_stats()
    except Exception:  # noqa: BLE001 - 启动期卫生操作，失败不阻断启动
        logging.getLogger(__name__).warning("任务统计口径回填失败", exc_info=True)
    # P2⑥：清扫崩溃残留的网关 root 凭据（relay_sshd 注入打标行）
    try:
        from app.services import relay_sshd
        relay_sshd.sweep_injected_creds()
    except Exception:  # noqa: BLE001 - 启动期卫生操作，失败不阻断启动
        logging.getLogger(__name__).warning("网关 root 凭据清扫失败", exc_info=True)
    # 存量单行备份配置 → 「默认位置」一次性迁移（幂等，设计 D7；
    # GET /db-backup/config 首读另有兜底，双保险）
    from app.services import db_backup_service
    await db_backup_service.ensure_targets_migrated()
    # 中继区域注册快照预热（relay_gateway 关闭时加载也无副作用）
    from app.services import relay_registry
    from app.services.gateways_inventory_service import migrate_gateways_file
    await relay_registry.ensure_fresh()
    try:
        async with AsyncSessionLocal() as s:
            await migrate_gateways_file(s)
    except Exception:  # 迁移失败不阻断启动（列表标志可见，重启/重保存可重试）
        logging.getLogger(__name__).warning("网关清单文件迁移失败", exc_info=True)
    refresh_task = asyncio.create_task(_relay_refresh_loop())
    # SQLite 异地备份调度（未启用/配置不全时 tick 内部直接跳过）
    from app.services import db_backup_service
    backup_task = asyncio.create_task(db_backup_service.backup_scheduler_loop())
    try:
        yield
    finally:
        refresh_task.cancel()
        backup_task.cancel()
        with suppress(asyncio.CancelledError):
            await refresh_task
        with suppress(asyncio.CancelledError):
            await backup_task
        from app.services.node_task_service import get_node_task_service
        get_node_task_service().shutdown_sync()
        await close_db()


app = FastAPI(title="Panshi Admin API", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:12345").split(",") if o.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── 响应 gzip 压缩：生产 dist 体积较大，原样传输浪费带宽 ─────────────
# minimum_size=1024 跳过小响应；starlette 内建按 content-type 排除
# text/event-stream（见 starlette/middleware/gzip.py DEFAULT_EXCLUDED_CONTENT_TYPES），
# 全部 SSE 流式端点（迁移/安装/中继/节点任务流）不受压缩影响。
app.add_middleware(GZipMiddleware, minimum_size=1024)

from app.core.maintenance import maintenance_middleware
app.middleware("http")(maintenance_middleware)


# ── 请求 ID 中间件：rid 注入 ContextVar（供日志 Filter 读取）+ 响应头 X-Request-ID ──
# 客户端报障时引用该 ID，即可在 app.log 中精确定位整条请求日志链。
# 注意：SSE 流式响应在中间件返回后才持续产出，流内日志不带 rid（已知边界，可接受）。
@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    rid = uuid4().hex[:12]
    token = _request_id_var.set(rid)
    try:
        response = await call_next(request)
        response.headers["X-Request-ID"] = rid
        return response
    finally:
        _request_id_var.reset(token)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    # 只记日志，不向客户端泄漏内部错误细节（路径/堆栈/DB 信息）
    logging.getLogger("app").error(
        "Unhandled error: %s %s | %s",
        request.method, request.url.path, exc, exc_info=True,
    )
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "服务器内部错误"},
    )


# ── Always-on routes ────────────────────────────────────────────────
# audit_start 依赖先于路由自身鉴权依赖执行：创建审计骨架（同事务），
# 鉴权成功后由 deps 回填用户；鉴权失败/异常随事务回滚自然丢弃
from fastapi import Depends

from app.core.audit_hook import audit_start, validate_route_map

app.include_router(api_router, prefix="/api/v1", dependencies=[Depends(audit_start)])

# ── Feature-gated routes ────────────────────────────────────────────
# Each router is only registered if the corresponding feature is enabled
# in the deployment's features.yaml configuration.
for feature_name, router in feature_routers.items():
    if feature_enabled(feature_name):
        app.include_router(router, prefix="/api/v1", dependencies=[Depends(audit_start)])


# 启动校验：mutating 路由既无显式映射也无法推断时告警（audit-log-full-coverage 1.3）
def _validate_audit_route_map():
    missing = validate_route_map(app)
    for method, path in missing:
        logging.getLogger("app.audit").warning(
            "审计路由映射缺失（将不被审计）: %s %s", method, path
        )
    if missing:
        logging.getLogger("app.audit").warning("共 %d 条路由缺少审计映射", len(missing))


_validate_audit_route_map()


@app.get("/health")
async def health_check():
    return {"status": "ok"}


# ── 未匹配 API 路径兜底 ──────────────────────────────────────────────
# 文末的 SPA 静态挂载挂在 "/" 上，会吞掉所有未匹配路径：GET 返回 200 + index.html
# （不校验 content-type 的调用方会误判为成功），非 GET 返回 405 Method Not Allowed。
# 此处为未匹配的 /api 路径返回统一 JSON 404。必须注册在全部 API 路由之后、
# 静态挂载之前（FastAPI 按注册顺序匹配，API 路由优先级因此更高）。
@app.api_route(
    "/api/{rest:path}",
    methods=["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"],
    include_in_schema=False,
)
async def api_not_found(rest: str):
    raise HTTPException(status_code=404, detail=f"接口不存在：/api/{rest}（请检查请求地址，或刷新页面获取最新菜单）")


# ── 部署模式：后端托管前端静态文件 ──
# 当 frontend/dist/ 存在时，自动挂载为根路径静态文件服务
# 注意：必须在 API 路由之后挂载，确保 API 优先级高于静态文件
_frontend_dist = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
if _frontend_dist.is_dir():
    from pathlib import Path as _Path
    from starlette.staticfiles import StaticFiles as _StaticFiles
    from starlette.responses import FileResponse as _FileResponse

    class _SPAStaticFiles(_StaticFiles):
        """StaticFiles with SPA fallback — serves index.html for unmatched paths."""
        async def get_response(self, path: str, scope):
            try:
                response = await super().get_response(path, scope)
                if response.status_code == 404:
                    idx = _Path(str(self.directory)) / "index.html"
                    if idx.exists():
                        return _FileResponse(str(idx))
                return response
            except Exception as e:
                if type(e).__name__ == "HTTPException" and getattr(e, 'status_code', None) == 404:
                    idx = _Path(str(self.directory)) / "index.html"
                    if idx.exists():
                        return _FileResponse(str(idx))
                raise

    app.mount("/", _SPAStaticFiles(directory=str(_frontend_dist), html=True), name="frontend")