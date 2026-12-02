import asyncio
import json
import os
import shutil
import io
import zipfile
from typing import Optional

from fastapi import APIRouter, Body, Depends, HTTPException, status, Query, UploadFile, File, Request
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.features import static_zip_max_mb
from app.config import MAX_PAGE_SIZE
from app.models.cluster import Cluster, Node, ConfigVersion, Route, RoutePlugin
from app.models.static_resource import StaticResource
from app.schemas.static_resource import (
    StaticResourceCreate,
    StaticResourceUpdate,
    StaticResourceResponse,
    StaticResourceListResponse,
)
from app.services import edge_sync
from app.schemas.cluster import DeleteClusterRequest, PublishRequest
from app.services.edge_client import EdgeClient, EdgeConnectionError, EdgeAPIError
from app.services.edge_logger import get_edge_logger

from app.core.deps import require_permission

router = APIRouter(prefix="/clusters/{cluster_id}/static-resources", tags=["static-resources"], dependencies=[Depends(require_permission('clusters'))])

ALLOWED_SORT_FIELDS = {"name", "created_at"}
ALLOWED_SEARCH_FIELDS = {"name", "description"}

# 存储根单一事实源在服务层（BE-14：消除 services → api 反向依赖）。本模块按模块属性
# 动态读取（static_storage.BASE_STORAGE_DIR），保持测试 monkeypatch 单点即可同时影响
# 路由与服务两条删除路径。
from app.services import static_storage

# 静态资源 zip 上传大小上限：由 features.yaml 的 limits.static_zip_max_mb 决定
# （static-zip-limit-config，缺省 32MB，mtime 热加载）。经中继发布是把整个 zip 作为
# PUT body 发给网关（publish_static_resource），超过网关 nginx client_max_body_size
# 会在发布腿报 413；上传腿在此提前拦截，也避免无上限全量读入内存。
def _zip_limit_bytes() -> int:
    """当前生效的 zip 上限（字节）。唯一入口：两处校验 + 报错文案 + 413 说明。"""
    return static_zip_max_mb() * 1024 * 1024


def _get_storage_path(edge_uuid: str, version: int) -> str:
    """Generate storage path: {BASE}/static/{edge_uuid}/{version}.zip"""
    return os.path.join(static_storage.BASE_STORAGE_DIR, edge_uuid, f"{version}.zip")


def _parse_publish_detail(raw: Optional[str]) -> Optional[dict]:
    """last_publish_detail TEXT 列（JSON 字符串）→ 解析对象；损坏/为空返回 None。"""
    if not raw:
        return None
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else None
    except (ValueError, TypeError):
        return None


def _rebuild_node_results(detail: Optional[dict]) -> dict:
    """从旧 detail 重建按节点累积映射（static-resources-ux-close-loop 10.3 缺口修正）。

    优先取 detail["node_results"]（本次修复起每次发布都会写入）；旧 detail 无该键时
    从 total/success/failed_nodes 尽力重建——失败节点按 node_id（缺则按 node 串）落败，
    历史成功节点身份不可考，以 legacy-ok-* 占位键保持计数；重建为空视为首次发布（纯覆盖）。
    """
    if not isinstance(detail, dict):
        return {}
    stored = detail.get("node_results")
    if isinstance(stored, dict) and stored:
        return dict(stored)
    total = detail.get("total") or 0
    if not total:
        return {}
    results: dict = {}
    for fn in detail.get("failed_nodes") or []:
        if not isinstance(fn, dict):
            continue
        key = str(fn.get("node_id") if fn.get("node_id") is not None else fn.get("node"))
        results[key] = {"node": fn.get("node"), "ok": False, "error": fn.get("error") or ""}
    success_count = int(detail.get("success") or 0)
    for i in range(success_count):
        results[f"legacy-ok-{i}"] = {"node": "（历史节点）", "ok": True, "error": ""}
    return results


def resource_to_response(
    r: StaticResource,
    route_exists: Optional[bool] = None,
    route_info: Optional[dict] = None,
) -> StaticResourceResponse:
    return StaticResourceResponse(
        id=r.id,
        cluster_id=r.cluster_id,
        route_id=r.route_id,
        edge_uuid=r.edge_uuid,
        name=r.name,
        url_path=r.url_path,
        description=r.description,
        file_size=r.file_size,
        storage_path=r.storage_path,
        current_version=r.current_version,
        route_name=(route_info or {}).get("name"),
        route_uri=(route_info or {}).get("uri"),
        last_publish_ok=r.last_publish_ok,
        last_published_at=r.last_published_at.isoformat() + "Z" if r.last_published_at else None,
        route_exists=route_exists,
        last_publish_detail=_parse_publish_detail(r.last_publish_detail),
        created_at=r.created_at.isoformat() + "Z" if r.created_at else None,
        updated_at=r.updated_at.isoformat() + "Z" if r.updated_at else None,
    )


async def _get_route_with_plugins(db: AsyncSession, cluster_id: int, route_id: int):
    """Get a route and verify it has static_resource plugin and URI ends with *."""
    route_result = await db.execute(
        select(Route).where(Route.id == route_id, Route.cluster_id == cluster_id)
    )
    route = route_result.scalar_one_or_none()
    if not route:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="路由不存在")

    uri = (route.uri or "").strip()
    if not uri.endswith("/*"):
        raise HTTPException(status_code=400, detail="路由路径必须以 /* 结尾")

    if route.current_version is None:
        raise HTTPException(status_code=400, detail="路由必须先发布到 Edge 节点")

    plugin_result = await db.execute(
        select(RoutePlugin).where(
            RoutePlugin.route_id == route_id,
            RoutePlugin.plugin_name == "static_resource",
        )
    )
    if not plugin_result.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="静态资源路由必须加载 static_resource 插件")

    return route


async def _route_exists_map(db: AsyncSession, resources: list[StaticResource]) -> dict[int, bool]:
    """route_id → EXISTS(路由行) 映射（static-resources-ux-close-loop 组 5：孤儿路由=false）。"""
    route_ids = {r.route_id for r in resources if r.route_id is not None}
    if not route_ids:
        return {}
    rows = await db.execute(select(Route.id).where(Route.id.in_(route_ids)))
    existing = {row[0] for row in rows.all()}
    return {rid: rid in existing for rid in route_ids}


async def _route_info_map(db: AsyncSession, resources: list[StaticResource]) -> dict[int, dict]:
    """route_id → {name, uri} 映射（卡页「绑定 · 路由名」展示；孤儿路由无条目）。"""
    route_ids = {r.route_id for r in resources if r.route_id is not None}
    if not route_ids:
        return {}
    rows = await db.execute(select(Route.id, Route.name, Route.uri).where(Route.id.in_(route_ids)))
    return {row[0]: {"name": row[1], "uri": row[2]} for row in rows.all()}


@router.get("", response_model=StaticResourceListResponse)
async def list_static_resources(
    cluster_id: int,
    db: AsyncSession = Depends(get_db),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=MAX_PAGE_SIZE),
    sort_by: Optional[str] = Query(None),
    sort_order: Optional[str] = Query("asc", pattern="^(asc|desc)$"),
    search: Optional[str] = Query(None),
    search_field: Optional[str] = Query(None),
):
    query = select(StaticResource).where(StaticResource.cluster_id == cluster_id)

    if search:
        pattern = f"%{search}%"
        if search_field and search_field in ALLOWED_SEARCH_FIELDS:
            col = getattr(StaticResource, search_field)
            query = query.where(col.ilike(pattern))
        else:
            from sqlalchemy import or_
            conditions = [
                getattr(StaticResource, f).ilike(pattern)
                for f in ALLOWED_SEARCH_FIELDS
            ]
            query = query.where(or_(*conditions))

    if sort_by and sort_by in ALLOWED_SORT_FIELDS:
        col = getattr(StaticResource, sort_by)
        if sort_order == "desc":
            col = col.desc()
        query = query.order_by(col)

    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar() or 0

    offset = (page - 1) * page_size
    query = query.offset(offset).limit(page_size)
    result = await db.execute(query)
    resources = result.scalars().all()

    exists_map = await _route_exists_map(db, resources)
    route_info_map = await _route_info_map(db, resources)

    return StaticResourceListResponse(
        total=total,
        items=[
            resource_to_response(
                r,
                route_exists=exists_map.get(r.route_id, False),
                route_info=route_info_map.get(r.route_id),
            )
            for r in resources
        ],
    )


@router.post("", response_model=StaticResourceResponse, status_code=status.HTTP_201_CREATED)
async def create_static_resource(
    cluster_id: int,
    body: StaticResourceCreate,
    db: AsyncSession = Depends(get_db),
    request: Request = None,
):
    cluster_result = await db.execute(select(Cluster).where(Cluster.id == cluster_id))
    if not cluster_result.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="集群不存在")

    route = await _get_route_with_plugins(db, cluster_id, body.route_id)

    existing_result = await db.execute(
        select(StaticResource).where(
            StaticResource.cluster_id == cluster_id,
            StaticResource.route_id == body.route_id,
        )
    )
    existing_row = existing_result.scalar_one_or_none()
    if existing_row:
        raise HTTPException(
            status_code=409,
            detail=f"该路由已关联静态资源「{existing_row.name}」，请先删除该资源或更换路由",
        )

    resource = StaticResource(
        cluster_id=cluster_id,
        route_id=body.route_id,
        edge_uuid=route.edge_uuid,
        name=route.name,
        url_path=route.uri,
        description=body.description,
    )
    db.add(resource)
    await db.flush()  # 审计增强前先拿 id
    audit = getattr(request.state, "audit", None)
    if audit is not None:
        audit.resource_id = resource.id
        audit.detail = f"创建静态资源 {resource.name}"
    await db.commit()
    await db.refresh(resource)
    return resource_to_response(resource)


@router.get("/{resource_id}", response_model=StaticResourceResponse)
async def get_static_resource(
    cluster_id: int,
    resource_id: int,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(StaticResource).where(
            StaticResource.id == resource_id,
            StaticResource.cluster_id == cluster_id,
        )
    )
    resource = result.scalar_one_or_none()
    if not resource:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="静态资源不存在")
    return resource_to_response(resource)


@router.get("/{resource_id}/zip-contents")
async def get_static_resource_zip_contents(
    cluster_id: int,
    resource_id: int,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(StaticResource).where(
            StaticResource.id == resource_id,
            StaticResource.cluster_id == cluster_id,
        )
    )
    resource = result.scalar_one_or_none()
    if not resource:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="静态资源不存在")

    storage_path = resource.storage_path
    if not storage_path or not os.path.exists(storage_path):
        return {
            "items": [],
            "total_count": 0,
            "message": "暂未上传 ZIP 文件" if not storage_path else "ZIP 文件已被删除",
        }

    try:
        with zipfile.ZipFile(storage_path, "r") as zf:
            all_entries = zf.infolist()
    except (zipfile.BadZipFile, OSError):
        raise HTTPException(status_code=400, detail="无法读取 ZIP 文件")

    MAX_DISPLAY = 1000
    total_count = len(all_entries)
    display_entries = all_entries[:MAX_DISPLAY]

    items = []
    for entry in display_entries:
        dt = entry.date_time
        modified = f"{dt[0]:04d}-{dt[1]:02d}-{dt[2]:02d}T{dt[3]:02d}:{dt[4]:02d}:{dt[5]:02d}"
        items.append({
            "name": entry.filename,
            "file_size": entry.file_size,
            "compressed_size": entry.compress_size,
            "modified": modified,
        })

    return {"items": items, "total_count": total_count}


@router.put("/{resource_id}", response_model=StaticResourceResponse)
async def update_static_resource(
    cluster_id: int,
    resource_id: int,
    body: StaticResourceUpdate,
    db: AsyncSession = Depends(get_db),
    request: Request = None,
):
    result = await db.execute(
        select(StaticResource).where(
            StaticResource.id == resource_id,
            StaticResource.cluster_id == cluster_id,
        )
    )
    resource = result.scalar_one_or_none()
    if not resource:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="静态资源不存在")

    # static-resources-ux-close-loop 组 7（8.1）：route_id 换绑
    # 目标资格复用 _get_route_with_plugins（400 三态），他绑 409，成功四字段同步
    if body.route_id is not None and body.route_id != resource.route_id:
        target_route = await _get_route_with_plugins(db, cluster_id, body.route_id)

        bound_result = await db.execute(
            select(StaticResource).where(
                StaticResource.cluster_id == cluster_id,
                StaticResource.route_id == body.route_id,
                StaticResource.id != resource_id,
            )
        )
        bound = bound_result.scalar_one_or_none()
        if bound:
            raise HTTPException(
                status_code=409,
                detail=f"该路由已关联静态资源「{bound.name}」，请先删除该资源或更换路由",
            )

        resource.route_id = target_route.id
        resource.edge_uuid = target_route.edge_uuid
        resource.name = target_route.name
        resource.url_path = target_route.uri

    if body.description is not None:
        resource.description = body.description

    audit = getattr(getattr(request, "state", None), "audit", None)
    if audit is not None:
        audit.detail = f"更新静态资源 {resource.name}"
    await db.commit()
    await db.refresh(resource)
    return resource_to_response(resource)


@router.delete("/{resource_id}")
async def delete_static_resource(
    cluster_id: int,
    resource_id: int,
    body: DeleteClusterRequest = Body(...),
    db: AsyncSession = Depends(get_db),
    request: Request = None,
):
    if not body.delete_db and not body.delete_edge:
        raise HTTPException(status_code=400, detail="请至少选择一项：数据库 或 Edge 节点")

    result = await db.execute(
        select(StaticResource).where(
            StaticResource.id == resource_id,
            StaticResource.cluster_id == cluster_id,
        )
    )
    resource = result.scalar_one_or_none()
    if not resource:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="静态资源不存在")
    audit = getattr(request.state, "audit", None)
    if audit is not None:
        audit.detail = f"删除静态资源 {resource.name}"

    results = []

    if body.delete_db:
        if resource.storage_path and os.path.exists(resource.storage_path):
            os.remove(resource.storage_path)
        del_dir_name = resource.edge_uuid or str(resource.route_id)
        route_dir = os.path.join(static_storage.BASE_STORAGE_DIR, del_dir_name)
        # 越界防护（2026-09 安全缺陷修复）：edge_uuid 可能是历史脏数据
        # （如经恶意备份导入的 ../..），rmtree 前必须确认拼接结果解析后
        # 仍落在存储根目录内；越界即 400 拒绝，绝不执行 rmtree
        real_base = os.path.realpath(static_storage.BASE_STORAGE_DIR)
        real_dir = os.path.realpath(route_dir)
        if real_dir == real_base or not real_dir.startswith(real_base + os.sep):
            raise HTTPException(
                status_code=400,
                detail="静态资源存储目录越界，已拒绝删除（目录不在数据存储根内）")
        if os.path.exists(route_dir):
            shutil.rmtree(route_dir)
        await db.execute(
            ConfigVersion.__table__.delete().where(
                ConfigVersion.resource_type == "static_resource",
                ConfigVersion.resource_id == resource_id,
            )
        )
        await db.delete(resource)
        await db.commit()
        results.append({"scope": "database", "status": "success", "message": "数据库记录已删除，本地文件已清理"})

    if body.delete_edge and resource.edge_uuid:
        node_query = select(Node).where(Node.cluster_id == cluster_id, Node.status == 1)
        if body.node_ids:
            node_query = node_query.where(Node.id.in_(body.node_ids))
        nodes_result = await db.execute(node_query)
        nodes = nodes_result.scalars().all()
        edge_results = await edge_sync.delete_on_nodes(
            cluster_id, nodes, resource.edge_uuid,
            lambda client, uuid: client.raw_delete(f"/edge/panshi/admin_static_resources?edge_uuid={uuid}")
        )
        results.extend(edge_results)

    return {"message": "静态资源已删除", "results": results}


@router.post("/{resource_id}/upload", response_model=StaticResourceResponse)
async def upload_static_resource_zip(
    cluster_id: int,
    resource_id: int,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(StaticResource).where(
            StaticResource.id == resource_id,
            StaticResource.cluster_id == cluster_id,
        )
    )
    resource = result.scalar_one_or_none()
    if not resource:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="静态资源不存在")

    if not file.filename or not file.filename.endswith(".zip"):
        raise HTTPException(status_code=400, detail="仅支持 zip 格式文件")

    # 大小上限：优先用客户端声明的 file.size 拦截（避免超限内容全量读入内存）
    limit_bytes = _zip_limit_bytes()
    limit_mb = static_zip_max_mb()
    if file.size is not None and file.size > limit_bytes:
        raise HTTPException(
            status_code=400,
            detail=f"zip 文件过大：上限 {limit_mb}MB（部署配置 limits.static_zip_max_mb）")

    # file.size 可能为 None（multipart 解析器之外路径）：最多读上限+1 字节做防御校验
    content = await file.read(limit_bytes + 1)
    if not content:
        raise HTTPException(status_code=400, detail="文件内容为空")
    if len(content) > limit_bytes:
        raise HTTPException(
            status_code=400,
            detail=f"zip 文件过大：上限 {limit_mb}MB（部署配置 limits.static_zip_max_mb）")

    if not zipfile.is_zipfile(io.BytesIO(content)):
        raise HTTPException(status_code=400, detail="无效的 zip 文件")

    if resource.current_version is None:
        resource.current_version = 0
    next_version = resource.current_version + 1

    edge_uuid = resource.edge_uuid or str(resource.route_id)
    storage_path = _get_storage_path(edge_uuid, next_version)
    os.makedirs(os.path.dirname(storage_path), exist_ok=True)

    with open(storage_path, "wb") as f:
        f.write(content)

    resource.storage_path = storage_path
    resource.file_size = len(content)
    resource.current_version = next_version

    db.add(ConfigVersion(
        cluster_id=cluster_id,
        resource_type="static_resource",
        resource_id=resource.id,
        version=next_version,
        config=json.dumps({
            "file_size": len(content),
            "file_path": storage_path,
            "route_id": resource.route_id,
            "edge_uuid": resource.edge_uuid,
        }, ensure_ascii=False),
        created_by="system",
    ))
    await db.commit()
    await db.refresh(resource)
    return resource_to_response(resource)


def _publish_error_detail(e: Exception) -> str:
    """逐节点发布失败文本。

    仅 413 特判为可读说明（经中继时网关 nginx client_max_body_size 可能被超出），
    其余错误一律原样 str(e)。不吞异常、不影响 all_success 判定。
    """
    if isinstance(e, EdgeAPIError) and e.status_code == 413:
        return (
            "请求体过大（413）：发布是把整个 zip 作为请求体转发，网关（经中继）或"
            " Edge 自身（直连）的 nginx client_max_body_size 可能小于当前平台上限"
            f"（{static_zip_max_mb()}MB，见 features.yaml limits.static_zip_max_mb）；"
            f"可缩小 zip、调大对应 nginx 上限，或改用其它路径。原始错误：{e}"
        )
    return str(e)


@router.post("/{resource_id}/publish")
async def publish_static_resource(
    cluster_id: int,
    resource_id: int,
    req: Optional[PublishRequest] = None,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(StaticResource).where(
            StaticResource.id == resource_id,
            StaticResource.cluster_id == cluster_id,
        )
    )
    resource = result.scalar_one_or_none()
    if not resource:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="静态资源不存在")

    if not resource.storage_path or not os.path.exists(resource.storage_path):
        raise HTTPException(status_code=400, detail="请先上传 zip 文件")

    cluster_result = await db.execute(select(Cluster).where(Cluster.id == cluster_id))
    cluster = cluster_result.scalar_one_or_none()

    if req and req.node_ids:
        nodes_result = await db.execute(
            select(Node).where(Node.id.in_(req.node_ids), Node.cluster_id == cluster_id)
        )
    else:
        nodes_result = await db.execute(
            select(Node).where(
                Node.cluster_id == cluster_id,
                Node.status == 1,
            )
        )
    nodes = nodes_result.scalars().all()
    if not nodes:
        raise HTTPException(status_code=400, detail="没有活跃的 Edge 节点")

    # static-resources-ux-close-loop 组 5（#29 同型修复）：节点 IO 是 30s 级外部调用，
    # 读事务不得横跨 IO——commit 前把循环所需字段全部取本地变量（expire_on_commit 下
    # 访问过期 ORM 属性会触发隐式 refresh，既慢又重开事务）
    rid = resource.id
    storage_path = resource.storage_path
    resource_name = resource.name
    current_version = resource.current_version
    edge_uuid = resource.edge_uuid or ""
    cluster_name = cluster.name if cluster else str(cluster_id)
    node_infos = [{"id": n.id, "ip": n.ip, "port": n.management_port} for n in nodes]
    # 10.3 缺口修正：旧 detail 必须在首次 commit 前预取（expire_on_commit 下 commit 后
    # 访问 ORM 属性会隐式 refresh 重开事务，#29 范式）
    old_detail_raw = resource.last_publish_detail
    with open(storage_path, "rb") as f:
        zip_data = f.read()

    await db.commit()  # 结束事务 + 落审计骨架；此后到第二事务前不再触碰 ORM 属性

    results = []
    all_success = True
    edge_logger = get_edge_logger()
    path = f"/edge/panshi/admin_static_resources?edge_uuid={edge_uuid}"

    for node in node_infos:
        node_result: dict = {
            "node": f"{node['ip']}:{node['port']}",
            "node_id": node["id"],
            "status": "pending",
        }
        try:
            client = EdgeClient(
                cluster_id=cluster_id,
                node_ip=node["ip"],
                node_port=node["port"],
            )
            edge_sync.mark_route(node_result, client)
            # zip 上传经中继可达 32m，raw_put 内层 timeout=30s——卸载到线程，
            # 避免同步 httpx 阻塞事件循环（构造/mark_route 留事件循环）
            response = await asyncio.to_thread(client.raw_put, path, zip_data)

            node_result["status"] = "success"
            results.append(node_result)

            edge_logger.log_publish_result(
                resource_type="static_resource",
                cluster_id=cluster_id,
                cluster_name=cluster_name,
                resource_id=rid,
                resource_name=resource_name,
                method="PUT",
                path=path,
                request_body=None,
                encrypted_body=None,
                response_status=200,
                response_body=response,
                error=None,
            )
        except (EdgeConnectionError, EdgeAPIError) as e:
            node_result["status"] = "failed"
            node_result["error"] = _publish_error_detail(e)
            results.append(node_result)
            all_success = False

            edge_logger.log_publish_result(
                resource_type="static_resource",
                cluster_id=cluster_id,
                cluster_name=cluster_name,
                resource_id=rid,
                resource_name=resource_name,
                method="PUT",
                path=path,
                request_body=None,
                encrypted_body=None,
                response_status=getattr(e, 'status_code', None),
                response_body=getattr(e, 'response_body', None),
                error=e,
            )

    # 第二事务写回发布结果（static-resources-ux-close-loop 组 5 + 10.3 修正）：
    # 全成功/部分失败/全失败均落三列；detail 为 TEXT 存 JSON（#48：必须 json.dumps）。
    # detail 按节点累积合并：本次运行覆盖其涉及的节点，未涉及的节点保留旧判定——
    # 「重发失败节点」后其余节点计数不丢（否则徽章会从 2/3 失败跳成已分发 1/1）。
    run_map = {
        str(r.get("node_id")): {"node": r["node"], "ok": r["status"] == "success", "error": r.get("error", "")}
        for r in results
    }
    merged_results = {**_rebuild_node_results(_parse_publish_detail(old_detail_raw)), **run_map}
    merged_failed = [
        {
            "node": v.get("node"),
            "node_id": int(k) if str(k).isdigit() else None,
            "error": v.get("error") or "",
        }
        for k, v in merged_results.items()
        if not v.get("ok")
    ]
    merged_ok_count = sum(1 for v in merged_results.values() if v.get("ok"))
    detail = {
        "total": len(merged_results),
        "success": merged_ok_count,
        "failed": len(merged_failed),
        "failed_nodes": merged_failed,
        "route": next((r.get("route") for r in results if r.get("route")), None),
        "node_results": merged_results,
    }
    persisted_ok = len(merged_failed) == 0
    from datetime import datetime as _dt

    from sqlalchemy import update as _update

    await db.execute(
        _update(StaticResource)
        .where(StaticResource.id == rid)
        .values(
            last_publish_ok=persisted_ok,
            last_publish_detail=json.dumps(detail, ensure_ascii=False),
            last_published_at=_dt.utcnow(),
        )
    )
    await db.commit()

    return {
        "success": all_success,  # 语义=本次运行全部成功（日志/结果行）；徽章看持久化的 accumulated 状态
        "current_version": current_version,
        "results": results,
        "detail": detail,
    }


@router.get("/{resource_id}/history")
async def get_static_resource_history(
    cluster_id: int,
    resource_id: int,
    db: AsyncSession = Depends(get_db),
):

    sr = await db.execute(
        select(StaticResource).where(StaticResource.id == resource_id, StaticResource.cluster_id == cluster_id)
    )
    resource = sr.scalar_one_or_none()
    return await edge_sync.list_config_versions(
        db, resource_type="static_resource", resource_id=resource_id,
        current_version=resource.current_version if resource else None,
    )


@router.delete("/{resource_id}/history/{version_id}")
async def delete_static_resource_history(
    cluster_id: int,
    resource_id: int,
    version_id: int,
    db: AsyncSession = Depends(get_db),
):

    await edge_sync.delete_config_version(db, resource_type="static_resource", resource_id=resource_id, history_id=version_id)
    return {"message": "历史版本已删除"}


@router.post("/{resource_id}/rollback/{version}")
async def rollback_static_resource(
    cluster_id: int,
    resource_id: int,
    version: int,
    db: AsyncSession = Depends(get_db),
):
    async def _restore(_db, resource, cfg):
        resource.storage_path = cfg.get("file_path", resource.storage_path)
        resource.file_size = cfg.get("file_size", resource.file_size)

    await edge_sync.rollback_resource(
        db, StaticResource, resource_type="static_resource", resource_id=resource_id, version=version,
        not_found_detail="静态资源不存在", cluster_id=cluster_id, restore_fn=_restore)
    return {"message": f"已回滚到版本 v{version}", "current_version": version}
