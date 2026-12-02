import asyncio
import json
from datetime import datetime, timezone

from fastapi import APIRouter, Body, Depends, HTTPException, Query, status, Request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, or_
from typing import Optional, List
from pydantic import BaseModel

from app.config import MAX_PAGE_SIZE
from app.core.database import get_db
from app.core.deps import require_permission
from app.models.cluster import Cluster, Upstream, UpstreamTarget, Route, RoutePlugin, Node, ConfigVersion, PluginConfig, GlobalRule, PluginMetadata, StreamProxy
from app.models.static_resource import StaticResource
from app.models.ssl import SslCertificate
from app.models.user import User, UserCluster
from app.schemas.cluster import (
    ClusterCreate, ClusterUpdate, ClusterResponse, ClusterListResponse,
    DeleteClusterRequest,
)
from app.services import edge_sync
from app.services import relay_registry
from app.services.audit import enrich_audit
from app.services.edge_client import EdgeClient, EdgeConnectionError, EdgeAPIError

router = APIRouter(prefix="/clusters", tags=["clusters"])


@router.get("/my", response_model=ClusterListResponse)
async def list_my_clusters(
    page: int = 1,
    page_size: int = Query(200, ge=1, le=MAX_PAGE_SIZE),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission('clusters'))
):
    assigned_ids = select(UserCluster.cluster_id).where(UserCluster.user_id == current_user.id)
    query = select(Cluster).where(Cluster.id.in_(assigned_ids))

    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    query = query.offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(query)
    clusters = result.scalars().all()

    items = []
    cids = [c.id for c in clusters]
    (node_counts, healthy_counts, up_counts, rt_counts, pc_counts,
     gr_counts, sr_counts, pm_counts, nodes_by_cluster) = await edge_sync.batch_load_cluster_stats(db, clusters, cids)

    # has_published：存在任一 ConfigVersion 的集群集合（单查询全量 map，集群卡片发布 chip 判定口径；
    # 列表与 my 两个入口同口径）
    published_ids = set((await db.execute(select(ConfigVersion.cluster_id).distinct())).scalars().all())

    for c in clusters:
        cluster_resp = ClusterResponse.model_validate(c)
        cluster_resp.has_published = c.id in published_ids
        cluster_resp.node_count = node_counts.get(c.id, 0)
        cluster_resp.healthy_node_count = healthy_counts.get(c.id, 0)
        cluster_resp.upstream_count = up_counts.get(c.id, 0)
        cluster_resp.route_count = rt_counts.get(c.id, 0)
        cluster_resp.plugin_config_count = pc_counts.get(c.id, 0)
        cluster_resp.global_rule_count = gr_counts.get(c.id, 0)
        cluster_resp.static_resource_count = sr_counts.get(c.id, 0)
        cluster_resp.plugin_metadata_count = pm_counts.get(c.id, 0)
        cluster_resp.nodes = nodes_by_cluster.get(c.id, [])
        items.append(cluster_resp)

    return ClusterListResponse(total=total, items=items)


@router.get("", response_model=ClusterListResponse)
async def list_clusters(
    keyword: Optional[str] = None,
    page: int = 1,
    page_size: int = Query(200, ge=1, le=MAX_PAGE_SIZE),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission('clusters')),
):
    query = select(Cluster)

    # 非管理员仅见被分配集群（sys_user_cluster）；此前为无鉴权 + 手工解码 token 的软化实现，
    # 匿名请求会看到全量集群（v3 8A 修复，守卫测试 test_security_guard.py 采样防回归）
    if current_user.role != "admin":
        assigned_ids = select(UserCluster.cluster_id).where(UserCluster.user_id == current_user.id)
        query = query.where(Cluster.id.in_(assigned_ids))

    if keyword:
        query = query.where(Cluster.name.contains(keyword) | Cluster.display_name.contains(keyword))

    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    query = query.offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(query)
    clusters = result.scalars().all()

    items = []
    cids = [c.id for c in clusters]
    (node_counts, healthy_counts, up_counts, rt_counts, pc_counts,
     gr_counts, sr_counts, pm_counts, nodes_by_cluster) = await edge_sync.batch_load_cluster_stats(db, clusters, cids)

    # has_published：存在任一 ConfigVersion 的集群集合（单查询全量 map，集群卡片发布 chip 判定口径；
    # 列表与 my 两个入口同口径）
    published_ids = set((await db.execute(select(ConfigVersion.cluster_id).distinct())).scalars().all())

    for c in clusters:
        cluster_resp = ClusterResponse.model_validate(c)
        cluster_resp.has_published = c.id in published_ids
        cluster_resp.node_count = node_counts.get(c.id, 0)
        cluster_resp.healthy_node_count = healthy_counts.get(c.id, 0)
        cluster_resp.upstream_count = up_counts.get(c.id, 0)
        cluster_resp.route_count = rt_counts.get(c.id, 0)
        cluster_resp.plugin_config_count = pc_counts.get(c.id, 0)
        cluster_resp.global_rule_count = gr_counts.get(c.id, 0)
        cluster_resp.static_resource_count = sr_counts.get(c.id, 0)
        cluster_resp.plugin_metadata_count = pm_counts.get(c.id, 0)
        cluster_resp.nodes = nodes_by_cluster.get(c.id, [])
        items.append(cluster_resp)

    return ClusterListResponse(total=total, items=items)


@router.post("", response_model=ClusterResponse, status_code=status.HTTP_201_CREATED)
async def create_cluster(
    cluster: ClusterCreate,
    request: Request = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission('clusters'))
):
    result = await db.execute(select(Cluster).where(Cluster.name == cluster.name))
    if result.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="集群名称已存在")

    if cluster.region_code:
        from app.models.relay import RelayGateway

        region = await db.execute(
            select(RelayGateway).where(RelayGateway.code == cluster.region_code)
        )
        if region.scalar_one_or_none() is None:
            raise HTTPException(status_code=400, detail="区域不存在")

    db_cluster = Cluster(**cluster.model_dump(), creator_id=current_user.id)
    db.add(db_cluster)
    await db.flush()  # 先拿 id；审计增强须在首次 flush 前写入骨架
    audit = getattr(request.state, "audit", None)
    if audit is not None:
        audit.resource_id = db_cluster.id
        audit.detail = f"创建集群 {db_cluster.name}"
    await db.commit()
    await db.refresh(db_cluster)

    existing = await db.execute(
        select(UserCluster).where(
            UserCluster.user_id == current_user.id,
            UserCluster.cluster_id == db_cluster.id
        )
    )
    if not existing.scalar_one_or_none():
        db.add(UserCluster(user_id=current_user.id, cluster_id=db_cluster.id))
        await db.commit()

    # 路由快照派生自 ps_cluster.region_code，写后强制重载（提交之后再调用）
    await relay_registry.refresh_routing()

    return ClusterResponse.model_validate(db_cluster)


@router.get("/{cluster_id}", response_model=ClusterResponse)
async def get_cluster(
    cluster_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission('clusters')),
):
    cluster = await edge_sync.get_or_404(db, Cluster, id=cluster_id, detail="集群不存在")
    return ClusterResponse.model_validate(cluster)


@router.put("/{cluster_id}", response_model=ClusterResponse)
async def update_cluster(cluster_id: int, cluster_update: ClusterUpdate, request: Request = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission('clusters'))):
    cluster = await edge_sync.get_or_404(db, Cluster, id=cluster_id, detail="集群不存在")

    if cluster_update.name is not None:
        existing = await db.execute(select(Cluster).where(Cluster.name == cluster_update.name, Cluster.id != cluster_id))
        if existing.scalar_one_or_none():
            raise HTTPException(status_code=400, detail="集群名称已存在")

    changes = {k: v for k, v in cluster_update.model_dump(exclude_unset=True).items()}
    if changes.get("region_code") == "":
        changes["region_code"] = None  # 空串视为清除挂接
    if changes.get("region_code"):
        from app.models.relay import RelayGateway

        region = await db.execute(
            select(RelayGateway).where(RelayGateway.code == changes["region_code"])
        )
        if region.scalar_one_or_none() is None:
            raise HTTPException(status_code=400, detail="区域不存在")
    old_values = {k: getattr(cluster, k, None) for k in changes}
    for key, value in changes.items():
        setattr(cluster, key, value)

    audit = getattr(request.state, "audit", None) if request is not None else None
    if audit is not None:
        audit.resource_id = cluster.id
        diff = ", ".join(f"{k} 从 '{old_values.get(k)}' 变更为 '{v}'" for k, v in changes.items() if old_values.get(k) != v)
        audit.detail = f"更新集群 {cluster.name}: {diff}" if diff else f"更新集群 {cluster.name}（无字段变化）"

    await db.commit()
    await db.refresh(cluster)
    # 区域挂接变更直接影响中继路由，写后强制重载快照
    await relay_registry.refresh_routing()
    return ClusterResponse.model_validate(cluster)


@router.get("/{cluster_id}/stats")
async def get_cluster_stats(
    cluster_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission('clusters')),
):
    result = await db.execute(select(Cluster).where(Cluster.id == cluster_id))
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="集群不存在")

    async def count(model, **filters):
        q = select(func.count()).select_from(model)
        for k, v in filters.items():
            q = q.where(getattr(model, k) == v)
        r = await db.execute(q)
        return r.scalar() or 0

    return {
        "nodes": await count(Node, cluster_id=cluster_id),
        "upstreams": await count(Upstream, cluster_id=cluster_id),
        "routes": await count(Route, cluster_id=cluster_id),
        "plugin_configs": await count(PluginConfig, cluster_id=cluster_id),
        "global_rules": await count(GlobalRule, cluster_id=cluster_id),
        "plugin_metadata": await count(PluginMetadata, cluster_id=cluster_id),
        "static_resources": await count(StaticResource, cluster_id=cluster_id),
        "config_versions": await count(ConfigVersion, cluster_id=cluster_id),
        "stream_proxies": await count(StreamProxy, cluster_id=cluster_id),
        "ssl_certificates": await count(SslCertificate, cluster_id=cluster_id),
    }


@router.delete("/{cluster_id}")
async def delete_cluster(
    cluster_id: int,
    body: Optional[DeleteClusterRequest] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission('clusters')),
    request: Request = None,
):

    if body is None:
        body = DeleteClusterRequest()
    delete_db = body.delete_db
    delete_edge = body.delete_edge

    if not delete_db and not delete_edge:
        raise HTTPException(status_code=400, detail="请至少选择一项：数据库 或 Edge 节点")

    cluster = await edge_sync.get_or_404(db, Cluster, id=cluster_id, detail="集群不存在")

    results = []

    if delete_edge:
        upstreams = (await db.execute(select(Upstream).where(Upstream.cluster_id == cluster_id))).scalars().all()
        routes = (await db.execute(select(Route).where(Route.cluster_id == cluster_id))).scalars().all()
        plugin_configs = (await db.execute(select(PluginConfig).where(PluginConfig.cluster_id == cluster_id))).scalars().all()
        global_rules = (await db.execute(select(GlobalRule).where(GlobalRule.cluster_id == cluster_id))).scalars().all()
        plugin_metadatas = (await db.execute(select(PluginMetadata).where(PluginMetadata.cluster_id == cluster_id))).scalars().all()
        stream_proxies = (await db.execute(select(StreamProxy).where(StreamProxy.cluster_id == cluster_id))).scalars().all()
        ssl_certificates = (await db.execute(select(SslCertificate).where(SslCertificate.cluster_id == cluster_id))).scalars().all()

        node_query = select(Node).where(Node.cluster_id == cluster_id, Node.status == 1)
        if body.node_ids:
            node_query = node_query.where(Node.id.in_(body.node_ids))
        nodes_result = await db.execute(node_query)
        active_nodes = nodes_result.scalars().all()

        if active_nodes:
            for node in active_nodes:
                node_result = {
                    "node": f"{node.ip}:{node.management_port}",
                    "scope": "edge",
                    "status": "pending",
                    "details": {
                        "routes": 0, "upstreams": 0, "plugin_configs": 0,
                        "global_rules": 0, "plugin_metadatas": 0,
                        "stream_proxies": 0, "ssl_certificates": 0,
                    },
                }
                try:
                    # 两段式卸载（design 决策 2 方案 B）：EdgeClient 构造留在
                    # 事件循环，「整个 per-node 删除批次」（七类资源循环 + errs
                    # 聚合）闭包为局部函数整体进单个 to_thread（对照本文件
                    # test_connection 的既有范例）；闭包内只有 client 调用与
                    # node_result 计数，禁止触碰请求级 db 会话。
                    client = EdgeClient(cluster_id, node_ip=node.ip, node_port=node.management_port)

                    def _delete_edge_batch() -> list[str]:
                        errs: list[str] = []
                        for r in routes:
                            try: client.delete_route(r.edge_uuid); node_result["details"]["routes"] += 1
                            except Exception: errs.append(f"route:{r.edge_uuid}")
                        for u in upstreams:
                            try: client.delete_upstream(u.edge_uuid); node_result["details"]["upstreams"] += 1
                            except Exception: errs.append(f"upstream:{u.edge_uuid}")
                        for p in plugin_configs:
                            try: client.delete_plugin_config(p.edge_uuid); node_result["details"]["plugin_configs"] += 1
                            except Exception: errs.append(f"plugin_config:{p.edge_uuid}")
                        for g in global_rules:
                            try: client.delete_global_rule(g.edge_uuid); node_result["details"]["global_rules"] += 1
                            except Exception: errs.append(f"global_rule:{g.edge_uuid}")
                        for pm in plugin_metadatas:
                            try: client.delete_plugin_metadata(pm.plugin_name); node_result["details"]["plugin_metadatas"] += 1
                            except Exception: errs.append(f"plugin_metadata:{pm.plugin_name}")
                        for sp in stream_proxies:
                            try: client.delete_stream_route(sp.edge_uuid); node_result["details"]["stream_proxies"] += 1
                            except Exception: errs.append(f"stream_proxy:{sp.edge_uuid}")
                        for sc in ssl_certificates:
                            try: client.delete_ssl(sc.edge_uuid); node_result["details"]["ssl_certificates"] += 1
                            except Exception: errs.append(f"ssl:{sc.edge_uuid}")
                        return errs

                    errs = await asyncio.to_thread(_delete_edge_batch)
                    if errs:
                        node_result["status"] = "failed"
                        node_result["error"] = f"部分失败: {', '.join(errs[:5])}"
                    else:
                        node_result["status"] = "success"
                except (EdgeConnectionError, EdgeAPIError) as e:
                    node_result["status"] = "failed"
                    node_result["error"] = str(e)
                results.append(node_result)

    if delete_db:
        db_details = {"routes": 0, "upstreams": 0, "plugin_configs": 0, "global_rules": 0, "plugin_metadatas": 0, "stream_proxies": 0, "ssl_certificates": 0, "nodes": 0, "config_versions": 0}

        cv_result = await db.execute(select(func.count()).select_from(ConfigVersion).where(ConfigVersion.cluster_id == cluster_id))
        db_details["config_versions"] = cv_result.scalar() or 0
        await db.execute(ConfigVersion.__table__.delete().where(ConfigVersion.cluster_id == cluster_id))

        sub_routes = select(Route.id).where(Route.cluster_id == cluster_id)
        await db.execute(RoutePlugin.__table__.delete().where(RoutePlugin.route_id.in_(sub_routes)))
        sub_upstreams = select(Upstream.id).where(Upstream.cluster_id == cluster_id)
        await db.execute(UpstreamTarget.__table__.delete().where(UpstreamTarget.upstream_id.in_(sub_upstreams)))

        route_result = await db.execute(select(func.count()).select_from(Route).where(Route.cluster_id == cluster_id))
        db_details["routes"] = route_result.scalar() or 0
        await db.execute(Route.__table__.delete().where(Route.cluster_id == cluster_id))

        upstream_result = await db.execute(select(func.count()).select_from(Upstream).where(Upstream.cluster_id == cluster_id))
        db_details["upstreams"] = upstream_result.scalar() or 0
        await db.execute(Upstream.__table__.delete().where(Upstream.cluster_id == cluster_id))

        pc_result = await db.execute(select(func.count()).select_from(PluginConfig).where(PluginConfig.cluster_id == cluster_id))
        db_details["plugin_configs"] = pc_result.scalar() or 0
        await db.execute(PluginConfig.__table__.delete().where(PluginConfig.cluster_id == cluster_id))

        gr_result = await db.execute(select(func.count()).select_from(GlobalRule).where(GlobalRule.cluster_id == cluster_id))
        db_details["global_rules"] = gr_result.scalar() or 0
        await db.execute(GlobalRule.__table__.delete().where(GlobalRule.cluster_id == cluster_id))

        pm_result = await db.execute(select(func.count()).select_from(PluginMetadata).where(PluginMetadata.cluster_id == cluster_id))
        db_details["plugin_metadatas"] = pm_result.scalar() or 0
        await db.execute(PluginMetadata.__table__.delete().where(PluginMetadata.cluster_id == cluster_id))

        sp_result = await db.execute(select(func.count()).select_from(StreamProxy).where(StreamProxy.cluster_id == cluster_id))
        db_details["stream_proxies"] = sp_result.scalar() or 0
        await db.execute(StreamProxy.__table__.delete().where(StreamProxy.cluster_id == cluster_id))

        sc_result = await db.execute(select(func.count()).select_from(SslCertificate).where(SslCertificate.cluster_id == cluster_id))
        db_details["ssl_certificates"] = sc_result.scalar() or 0
        await db.execute(SslCertificate.__table__.delete().where(SslCertificate.cluster_id == cluster_id))

        node_result = await db.execute(select(func.count()).select_from(Node).where(Node.cluster_id == cluster_id))
        db_details["nodes"] = node_result.scalar() or 0
        await db.execute(Node.__table__.delete().where(Node.cluster_id == cluster_id))

        enrich_audit(request, detail=f"删除集群 {cluster_id}（数据库+Edge）")
        await db.delete(cluster)
        await db.commit()

        # 集群（含其节点）已从库中移除，路由快照须重载
        await relay_registry.refresh_routing()

        results.append({"scope": "database", "status": "success", "message": "数据库记录已删除", "details": db_details})
        return {"message": "集群已删除", "results": results}

    return {"message": "Edge 节点数据已清理", "results": results}


class TestConnectionRequest(BaseModel):
    node_ids: List[int] = []


@router.post("/{cluster_id}/test")
async def test_connection(
    cluster_id: int,
    req: TestConnectionRequest = Body(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission('clusters')),
):
    cluster = await edge_sync.get_or_404(db, Cluster, id=cluster_id, detail="集群不存在")

    results: list[dict] = []
    for node_id in req.node_ids:
        node_result = await db.execute(select(Node).where(Node.id == node_id, Node.cluster_id == cluster_id))
        node = node_result.scalar_one_or_none()
        if not node:
            results.append({"node_id": node_id, "ip": "-", "port": 0, "ok": False, "msg": "节点不存在", "version": ""})
            continue

        port = node.management_port
        # 走实际管理路径的调试探测（中继感知）：EdgeClient 会按区域快照把
        # edge_url 改写为网关并设 X-Edge-Target。mark_route 在发起请求前调用，
        # 保证失败节点也带 route/relay_via。
        client = EdgeClient(cluster_id, node_ip=node.ip, node_port=port)
        node_result = {
            "node_id": node.id, "ip": node.ip, "port": port,
            "ok": False, "msg": "", "version": "",
        }
        edge_sync.mark_route(node_result, client)
        ok = False
        msg = ""
        try:
            # 最轻量只读探测：GET /edge/admin/plugins/list（仅返回插件名列表）。
            # offload 到线程，避免同步 httpx（最长 5s）阻塞事件循环。
            await asyncio.to_thread(client.list_available_plugins)
            ok, msg = True, "管理面可达"
        except EdgeConnectionError as e:
            msg = str(e)[:200]
        except EdgeAPIError as e:
            # 网关白名单拦截：可定位文案直接透出（非可达）。
            if e.status_code == 403 and client.relay_target:
                msg = str(e)
            else:
                # 有 HTTP 响应即通（Edge 自身 4xx 如 404 也算可达）。
                ok, msg = True, "管理面可达"
        node_result["ok"] = ok
        node_result["msg"] = msg

        node.status = 1 if ok else 0
        node.status_detail = json.dumps({
            "last_execution": datetime.now(timezone.utc).isoformat(),
            "last_tag": "tcp_test",
            "last_status": "ok" if ok else "failed",
            "last_error": None if ok else msg,
        }, ensure_ascii=False)
        results.append(node_result)

    await db.commit()
    return {"results": results}


@router.post("/{cluster_id}/sync")
async def sync_cluster(
    cluster_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission('clusters')),
):
    cluster = await edge_sync.get_or_404(db, Cluster, id=cluster_id, detail="集群不存在")

    return {"status": "ok", "message": "同步成功"}
