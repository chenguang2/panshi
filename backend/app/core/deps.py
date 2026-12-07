"""共享的 FastAPI 认证依赖。

统一原先散落在 clusters.py / users.py / ansible_inventory.py / database.py
中的重复认证实现；auth.py 保留其独立实现（含 user.status 校验，行为不同）。
"""
from typing import Optional

from fastapi import Depends, Header, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.config import PAGE_SIZE_HARD_MAX
from app.core.features import is_default_password_guard_enabled, page_size_max
from app.core.security import decode_access_token, password_version
from app.models.user import User, UserPermission

# 默认口令守卫白名单（default-password-guard-switch D3）：前缀精确清单，
# 仅放行自助改密 / 登出 / 本人权限查询。
_DEFAULT_PWD_ALLOWED_PATHS = (
    "/api/v1/auth/change-password",
    "/api/v1/auth/logout",
    "/api/v1/auth/me/permissions",
)


def _backfill_audit_user(request: Request | None, user: User) -> None:
    """鉴权通过后，把用户回填到审计骨架（audit_hook 预创建的 request.state.audit）。

    单一回填点：require_any_permission / get_current_user 解析出用户后调用；
    审计骨架由 audit_start 依赖更早创建，同一事务内补全 user 字段。
    """
    if request is None:
        return
    audit = getattr(request.state, "audit", None)
    if audit is not None:
        audit.user_id = user.id
        audit.username = user.username


async def page_size_param(page_size: int = Query(20, ge=1, le=PAGE_SIZE_HARD_MAX)) -> int:
    """分页单页上限（page-size-policy P1）：全站唯一校验点。

    两层防线：
    1. 静态硬上限 `PAGE_SIZE_HARD_MAX`（5000）—— 发版级，防滥用 / 防误配把单页放大到内存失控；
    2. 部署配置上限 `features.yaml limits.page_size_max`（缺省 500，100–5000，mtime 热加载）——
       请求期读取，改配置即生效免重启。

    超配置上限返回 422，detail 明示当前部署上限与配置项名（前端可提示运维调配置）。
    历史写法 `Query(20, ge=1, le=MAX_PAGE_SIZE)` 在导入期求值，读不到热加载配置，故统一改本依赖。
    """
    limit = page_size_max()
    if page_size > limit:
        raise HTTPException(
            status_code=422,
            detail=(
                f"page_size 最大 {limit}（当前部署上限，见 features.yaml limits.page_size_max）；"
                f"请求值 {page_size}"
            ),
        )
    return page_size


async def get_current_user(
    authorization: Optional[str] = Header(None),
    db: AsyncSession = Depends(get_db),
    request: Request = None,
) -> User:
    if not authorization:
        raise HTTPException(status_code=401, detail="未认证")

    try:
        if authorization.startswith("Bearer "):
            token = authorization[7:]
        else:
            token = authorization

        payload = decode_access_token(token)
        if payload is None:
            raise HTTPException(status_code=401, detail="未认证")

        user_id = int(payload.get("sub"))
        result = await db.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()

        if not user:
            raise HTTPException(status_code=401, detail="用户不存在")

        # 统一状态校验（原 auth.py 独立实现的行为，Phase 1 合并至此）：
        # 被禁用的用户即使持有未过期 token 也立即失效
        if user.status != 1:
            raise HTTPException(status_code=401, detail="用户已禁用")

        # pwd_ver 校验：token 签发时的 password_hash 摘要与当前 hash 不一致
        # 说明凭据已变更（重置密码/改密），存量 token 立即失效。
        # 无 pwd_ver claim 的 token（测试辅助函数在无 DB 场景下签发）不做校验，
        # 属已知残余风险：能伪造此类 token 的前提是持有 JWT_SECRET。
        pwd_ver = payload.get("pwd_ver")
        if pwd_ver is not None and pwd_ver != password_version(user.password_hash):
            raise HTTPException(status_code=401, detail="凭据已更新，请重新登录")

        # 默认口令守卫（default-password-guard-switch D3）：带 pwd_chg claim 的令牌
        # 在开关开启时仅放行白名单端点。判定实时读开关（中途关闭立即放行）；改密后
        # pwd_ver 吊销旧令牌自然收敛，无需清理。开关开启前签发的存量令牌无本 claim，
        # 不受拦截（最长 24h 或下次登录收敛，spec 已固化）。
        if payload.get("pwd_chg") and is_default_password_guard_enabled():
            path = request.url.path if request is not None else ""
            if not path.startswith(_DEFAULT_PWD_ALLOWED_PATHS):
                raise HTTPException(
                    status_code=403,
                    detail={
                        "code": "default_password_change_required",
                        "message": "检测到当前仍在使用默认口令，请先修改密码",
                    },
                )

        _backfill_audit_user(request, user)
        return user
    except HTTPException:
        raise
    except Exception:
        # 该映射是为兼容历史行为；但内部异常（如数据库错误被 autoflush 触发）
        # 静默变 401 会误导排障——必须留下原始异常日志。
        import logging

        logging.getLogger("app.auth").exception(
            "get_current_user 内部异常（映射为 401）: %s %s",
            request.method if request else "?",
            getattr(getattr(request, "url", None), "path", "?"),
        )
        raise HTTPException(status_code=401, detail="未认证")


async def get_current_admin_user(
    authorization: Optional[str] = Header(None),
    db: AsyncSession = Depends(get_db),
    request: Request = None,
) -> User:
    """管理员守卫：未认证 401，非 admin 角色 403。"""
    if not authorization:
        raise HTTPException(status_code=401, detail="未认证")
    try:
        token = authorization[7:] if authorization.startswith("Bearer ") else authorization
        payload = decode_access_token(token)
        if payload is None or payload.get("sub") is None:
            raise HTTPException(status_code=401, detail="未认证")
        user_id = int(payload["sub"])
        result = await db.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()
        if not user:
            raise HTTPException(status_code=401, detail="用户不存在")
        if user.role != "admin":
            raise HTTPException(status_code=403, detail="需要管理员权限")
        if user.status != 1:
            raise HTTPException(status_code=401, detail="用户已禁用")
        # pwd_ver 校验：与 get_current_user 同一吊销语义（管理员改密后旧 token
        # 不得继续操作 admin 端点）；无 claim 的测试 token 不校验。
        pwd_ver = payload.get("pwd_ver")
        if pwd_ver is not None and pwd_ver != password_version(user.password_hash):
            raise HTTPException(status_code=401, detail="凭据已更新，请重新登录")

        # 审计用户回填（对齐 get_current_user）：经本守卫放行的管理端点
        # （users/system 等）审计行此前 username 恒为 NULL。
        _backfill_audit_user(request, user)
        return user
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=401, detail="未认证")


def require_permission(resource: str):
    """资源级权限依赖工厂（Phase 6 / S6）。

    admin 角色直接放行；普通用户须拥有该资源的 UserPermission（enabled=1），
    否则 403。资源名与前端权限键一致（clusters/routes/upstreams/...）。
    """
    return require_any_permission(resource)


def require_any_permission(*resources: str):
    """多资源任一权限依赖工厂：拥有列表中任一资源权限即放行（如 /stream-proxies
    同时服务 stream_proxy 与 dns_proxy_udp 两种页面）。"""
    async def _dependency(
        current_user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db),
        request: Request = None,
    ) -> User:

        if current_user.role == "admin":
            return current_user
        result = await db.execute(
            select(UserPermission).where(
                UserPermission.user_id == current_user.id,
                UserPermission.resource_type.in_(resources),
                UserPermission.enabled == 1,
            )
        )
        if result.scalars().first() is None:
            raise HTTPException(
                status_code=403,
                detail=f"没有权限访问该资源（需要: {' / '.join(resources)}）",
            )
        return current_user

    return _dependency
