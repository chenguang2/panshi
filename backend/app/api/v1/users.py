from fastapi import APIRouter, Depends, HTTPException, status, Request, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete, func
from typing import Optional

from app.config import MAX_PAGE_SIZE
from app.core.database import get_db
from app.core.deps import get_current_user, get_current_admin_user
from app.core.security import hash_password
from app.models.user import User, UserPermission, UserCluster
from app.schemas.user import UserCreate, UserUpdate, UserResponse, UserListResponse, PasswordResetRequest, ClusterAssignRequest
from app.schemas.auth import PermissionRequest
from app.services import edge_sync
from app.services.audit import enrich_audit

router = APIRouter(prefix="/admin/users", tags=["admin-users"])


@router.get("/me", response_model=UserResponse)
async def get_current_user_info(
    current_user: User = Depends(get_current_user)
):
    return UserResponse.model_validate(current_user)


@router.get("", response_model=UserListResponse)
async def list_users(
    keyword: Optional[str] = None,
    role: Optional[str] = None,
    status: Optional[int] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=MAX_PAGE_SIZE),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin_user)
):
    query = select(User)

    if keyword:
        query = query.where(User.username.contains(keyword))
    if role:
        query = query.where(User.role == role)
    if status is not None:
        query = query.where(User.status == status)

    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    query = query.offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(query)
    users = result.scalars().all()

    items = []
    for u in users:
        user_data = UserResponse.model_validate(u)
        items.append(user_data)

    if users:
        user_ids = [u.id for u in users]
        perm_query = select(UserPermission).where(
            UserPermission.user_id.in_(user_ids),
            UserPermission.enabled == 1
        )
        perm_result = await db.execute(perm_query)
        for p in perm_result.scalars().all():
            for item in items:
                if item.id == p.user_id:
                    item.permissions.append(p.resource_type)
                    break

        cluster_query = select(UserCluster).where(
            UserCluster.user_id.in_(user_ids)
        )
        cluster_result = await db.execute(cluster_query)
        for uc in cluster_result.scalars().all():
            for item in items:
                if item.id == uc.user_id:
                    item.cluster_ids.append(uc.cluster_id)
                    break

    return UserListResponse(total=total, items=items)


@router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def create_user(
    user: UserCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin_user),
    request: Request = None,
):
    existing = await db.execute(select(User).where(User.username == user.username))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="用户名已存在")

    db_user = User(
        username=user.username,
        password_hash=hash_password(user.password),
        role=user.role,
        status=user.status
    )
    db.add(db_user)
    await db.flush()  # 先拿 id；审计增强须在 commit 前写入骨架
    enrich_audit(request, resource_id=db_user.id, detail=f"创建用户 {db_user.username}（role={db_user.role}）")
    await db.commit()
    await db.refresh(db_user)
    return UserResponse.model_validate(db_user)


@router.get("/status-counts")
async def list_user_status_counts(
    keyword: Optional[str] = None,
    role: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin_user),
):
    """状态/角色计数聚合（user-list-console-restyle：状态 chips 权威计数 + 页头角色徽标）。

    keyword/role 与列表业务筛选同口径；不含 status 自身——chips 自身入参会使其余
    分区归零（同 /routes/status-counts 约定，#85-④）。用户量级小，单查询全量聚合。
    """
    query = select(User)
    if keyword:
        query = query.where(User.username.contains(keyword))
    if role:
        query = query.where(User.role == role)
    rows = (await db.execute(query)).scalars().all()
    total = len(rows)
    enabled = sum(1 for u in rows if u.status == 1)
    admin = sum(1 for u in rows if u.role == "admin")
    return {
        "total": total,
        "enabled": enabled,
        "disabled": total - enabled,
        "admin": admin,
        "user": total - admin,
    }


@router.get("/{user_id}", response_model=UserResponse)
async def get_user(
    user_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin_user)
):
    user = await edge_sync.get_or_404(db, User, id=user_id, detail="用户不存在")
    return UserResponse.model_validate(user)


@router.put("/{user_id}", response_model=UserResponse)
async def update_user(
    user_id: int,
    user_update: UserUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin_user),
    request: Request = None,
):
    user = await edge_sync.get_or_404(db, User, id=user_id, detail="用户不存在")

    if user_update.role is not None:
        user.role = user_update.role
    if user_update.status is not None:
        user.status = user_update.status

    enrich_audit(request, resource_id=user.id, detail=f"更新用户 {user.username}")
    await db.commit()
    await db.refresh(user)
    return UserResponse.model_validate(user)


@router.delete("/{user_id}")
async def delete_user(
    user_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin_user),
    request: Request = None,
):
    user = await edge_sync.get_or_404(db, User, id=user_id, detail="用户不存在")

    if user.role == "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="不能删除管理员用户")

    # 级联清理关联数据：权限与集群授权（避免孤儿行 + SQLite 主键复用导致
    # 新用户意外继承已删用户的权限）
    await db.execute(delete(UserPermission).where(UserPermission.user_id == user_id))
    await db.execute(delete(UserCluster).where(UserCluster.user_id == user_id))

    enrich_audit(request, resource_id=user_id, detail=f"删除用户 {user.username}")
    await db.delete(user)
    await db.commit()
    return {"message": "用户已删除"}


@router.put("/{user_id}/password")
async def reset_password(
    user_id: int,
    request: PasswordResetRequest,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin_user)
):
    user = await edge_sync.get_or_404(db, User, id=user_id, detail="用户不存在")

    user.password_hash = hash_password(request.new_password)
    enrich_audit(http_request, resource_id=user_id, detail=f"重置用户 {user.username} 密码")
    await db.commit()
    return {"message": "密码重置成功"}


@router.get("/{user_id}/clusters")
async def get_user_clusters(
    user_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin_user)
):
    result = await db.execute(select(UserCluster).where(UserCluster.user_id == user_id))
    clusters = result.scalars().all()
    return {"cluster_ids": [c.cluster_id for c in clusters]}


@router.put("/{user_id}/clusters")
async def assign_clusters(
    user_id: int,
    request: ClusterAssignRequest,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin_user)
):
    await edge_sync.get_or_404(db, User, id=user_id, detail="用户不存在")

    await db.execute(UserCluster.__table__.delete().where(UserCluster.user_id == user_id))

    for cluster_id in request.cluster_ids:
        db.add(UserCluster(user_id=user_id, cluster_id=cluster_id))

    enrich_audit(http_request, resource_id=user_id, detail="分配集群权限")
    await db.commit()
    return {"message": "Clusters assigned"}


@router.get("/{user_id}/permissions")
async def get_user_permissions(
    user_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin_user)
):
    result = await db.execute(select(UserPermission).where(UserPermission.user_id == user_id, UserPermission.enabled == 1))
    perms = [p.resource_type for p in result.scalars().all()]
    return {"user_id": user_id, "permissions": perms}


@router.put("/{user_id}/permissions")
async def update_user_permissions(
    user_id: int,
    request: PermissionRequest,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin_user)
):
    await edge_sync.get_or_404(db, User, id=user_id, detail="用户不存在")

    await db.execute(UserPermission.__table__.delete().where(UserPermission.user_id == user_id))

    for perm in request.permissions:
        db.add(UserPermission(user_id=user_id, resource_type=perm, enabled=1))

    enrich_audit(http_request, resource_id=user_id, detail="更新用户权限")
    await db.commit()
    return {"message": "Permissions updated", "permissions": request.permissions}