"""
Shared Edge node synchronization utilities.

Extracts the repeated `for node in active_nodes: EdgeClient(...)` pattern
that appeared 12+ times across clusters.py, routes.py, and plugin_metadata.py.
"""

import asyncio
import json
import logging
from datetime import datetime
from typing import Any, Awaitable, Optional, Callable
from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, case, inspect as sa_inspect
from sqlalchemy.orm.attributes import flag_modified

from app.models.cluster import Cluster, Node, ConfigVersion, Upstream, Route, PluginConfig, GlobalRule, PluginMetadata
from app.models.static_resource import StaticResource
from app.schemas.cluster import ConfigVersionListResponse, ConfigVersionResponse
from app.services.edge_client import EdgeClient, EdgeConnectionError, EdgeAPIError
from app.services.plugin_metadata_legs import MetadataLegError
from app.services.edge_logger import get_edge_logger

logger = logging.getLogger(__name__)


async def get_or_404(
    db: AsyncSession,
    model: type,
    *,
    detail: Optional[str] = None,
    **filters: Any,
) -> Any:
    """Query a single row by filters and return it, or raise 404.

    Usage:
        route = await get_or_404(db, Route, id=route_id, cluster_id=cluster_id)
        # raises HTTPException(404, "Route不存在") if not found

    The error message defaults to ``{ModelName}不存在`` but can be overridden
    via the ``detail`` parameter.
    """
    query = select(model)
    for field, value in filters.items():
        query = query.where(getattr(model, field) == value)
    result = await db.execute(query)
    item = result.scalar_one_or_none()
    if not item:
        name = detail or f"{model.__name__}不存在"
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=name)
    return item


async def verify_node(
    db: AsyncSession,
    cluster_id: int,
    node_id: int,
) -> Node:
    """Return the node of a cluster or raise 404 ("节点不存在")."""
    return await get_or_404(db, Node, id=node_id, cluster_id=cluster_id, detail="节点不存在")


def restore_stream_proxy_common(target, cfg: dict) -> None:
    """DNS 代理 / 四层代理回滚的公共字段恢复（单一事实源）。

    两者共用 StreamProxy 表与快照类型；公共列（name/load_balance/scheme/
    remote_addr/sni/status/targets/timeout/keepalive_pool）的恢复语义必须同源，
    否则新增列时会漏改其一（AGENTS #18「同模型双形态」教训）。
    域内差异由调用方补充：DNS 版另恢复 dns_config/checks；四层版保持已批的
    D3 部分恢复语义（不恢复未列入白名单的列）。
    """
    for key in ("name", "load_balance", "scheme", "remote_addr", "sni", "status", "log_enabled"):
        if key in cfg:
            setattr(target, key, cfg[key])
    for json_key in ("targets", "timeout", "keepalive_pool"):
        if json_key in cfg:
            val = cfg[json_key]
            setattr(target, json_key, json.dumps(val) if isinstance(val, (list, dict)) else val)


async def rollback_resource(
    db: AsyncSession,
    model: type,
    *,
    resource_type: str,
    resource_id: int,
    version: int,
    not_found_detail: str,
    cluster_id: Optional[int] = None,
    loader: Optional[Callable[[AsyncSession], Awaitable]] = None,
    restore_fn: Optional[Callable] = None,
) -> Any:
    """通用版本回滚骨架：加载资源+版本 → 解析 config → restore_fn 恢复 → 更新 current_version → commit。

    Phase 3 收敛：替换 8 个 cluster_* 路由中重复的 rollback 前置/后置样板。
    - ``loader``：自定义资源加载器（默认按 model + id[/cluster_id] 走 get_or_404）；
    - ``restore_fn(db, resource, config_data)``：资源特定字段恢复逻辑（可 async，可空）；
    - 返回 resource，调用方自行构造响应体以保留各端点既有响应形状。
    """
    if loader is not None:
        resource = await loader(db)
    else:
        filters: dict[str, Any] = {"id": resource_id}
        if cluster_id is not None:
            filters["cluster_id"] = cluster_id
        resource = await get_or_404(db, model, detail=not_found_detail, **filters)

    config_version = await get_or_404(
        db, ConfigVersion,
        resource_type=resource_type, resource_id=resource_id, version=version,
        detail="版本不存在",
    )
    config_data = json.loads(config_version.config)

    if restore_fn is not None:
        result = restore_fn(db, resource, config_data)
        if result is not None and hasattr(result, "__await__"):
            await result

    resource.current_version = version
    # plugin-group-ux-close-loop D6：回滚清除上次发布状态（'partial' 不再掩盖
    # 「待发布」——四态判定顺序 partial 优先于 pending，回滚后用户恰恰需要被
    # 提示重新发布）。能力探测：无此列的资源不受影响（route/global_rule 等）。
    # updated_at 的 onupdate 随本次 commit 自然置位 → pending_publish 自然为真，
    # 回滚路径不特判 pending 输入（与 D1 正交）。
    if hasattr(resource, "last_publish_status"):
        resource.last_publish_status = None
        # republish-failed-nodes D10：回滚同时清失败明细（与状态同点，保持「无发布痕迹」语义）
        if hasattr(resource, "last_publish_detail"):
            resource.last_publish_detail = None
    await db.commit()
    return resource


async def publish_resource(
    db: AsyncSession,
    *,
    cluster_id: int,
    resource: Any,
    resource_type: str,
    config_data: dict,
    edge_data: Any,
    publish_fn: Callable,
    display_name: str,
    log_path: str,
    log_resource_id: Optional[int],
    log_resource_name: Optional[str],
    node_ids: Optional[list[int]] = None,
    cluster_name: Optional[str] = None,
    prefer_display_name: bool = False,
    no_nodes_status: str = "error",
    no_nodes_message: str = "集群中没有活跃的 edge 节点",
    log_method: str = "PUT",
    log_status: Optional[int] = 201,
    log_error_as_str: bool = False,
    post_version_hook: Optional[Callable[[], Awaitable[None]]] = None,
    post_publish_fn: Optional[Callable] = None,
) -> dict:
    """通用发布编排：建版本 →（钩子）→ 选节点 → 逐节点发布 + 日志 → 汇总响应。

    调用方只负责资源载荷构造与取回 resource；其余脚手架统一在此维护。
    差异点通过参数表达：
    - cluster_name: 已解析的集群名；None 时按 prefer_display_name 决定解析规则
    - no_nodes_status/no_nodes_message: 无活跃节点时的响应（route 为 "ok" + 前缀文案）
    - log_status: dns/stream 原实现不传 response_status，传 None 保持一致
    - log_error_as_str: dns/stream 原实现对错误日志做 str() 归一化
    - post_version_hook: 版本快照之后执行（ssl 的 CA 过期检查与证书链拼接）
    - post_publish_fn: 发布后的附加动作（plugin_metadata 的 reload_plugins）
    """
    new_version, publish_ts = await _create_config_version(
        db, resource_type, resource.id, cluster_id, config_data, resource,
        edge_data=edge_data,
    )

    if post_version_hook is not None:
        await post_version_hook()

    active_nodes = await get_active_nodes(cluster_id, db, node_ids)
    if not active_nodes:
        return {"status": no_nodes_status, "message": no_nodes_message, "version": new_version, "results": []}

    if cluster_name is None:
        cluster = await db.get(Cluster, cluster_id)
        if prefer_display_name:
            cluster_name = cluster.display_name or cluster.name or str(cluster_id) if cluster else str(cluster_id)
        else:
            cluster_name = cluster.name if cluster else str(cluster_id)

    edge_logger = get_edge_logger()

    def _log_fn(node_result, response, error, encrypted):
        kwargs = dict(
            resource_type=resource_type,
            cluster_id=cluster_id,
            cluster_name=cluster_name,
            resource_id=log_resource_id,
            resource_name=log_resource_name,
            method=log_method,
            path=log_path,
            request_body=edge_data,
            encrypted_body=encrypted,
            response_body=response,
            error=error,
        )
        if log_status is not None:
            kwargs["response_status"] = log_status
        if log_error_as_str:
            kwargs["response_body"] = response if error is None else None
            kwargs["error"] = str(error) if error else None
        return edge_logger.log_publish_result(**kwargs)

    post_log_fn = None
    if post_publish_fn is not None:
        def post_log_fn(node_result, response, error, encrypted):
            return edge_logger.log_publish_result(
                resource_type=resource_type,
                cluster_id=cluster_id,
                cluster_name=cluster_name,
                resource_id=log_resource_id,
                resource_name=log_resource_name,
                method="PUT",
                path="/edge/admin/plugins/reload",
                request_body={},
                encrypted_body=encrypted,
                response_status=200,
                response_body=response,
                error=error,
            )

    results, success_count, fail_count = await publish_to_nodes(
        cluster_id, active_nodes, edge_data,
        publish_fn=publish_fn,
        log_fn=_log_fn,
        post_publish_fn=post_publish_fn,
        post_log_fn=post_log_fn,
    )

    # partial 写回（upstream-publish-status spec / design D2）：任一节点失败 →
    # 'partial'，全部成功 → 清 NULL。hasattr 能力探测——其他资源加同名列即可接入，
    # 不逐资源复制。注意这是版本创建 commit 之后的第二次 UPDATE，会触发 onupdate
    # 把 updated_at 刷到晚于发布时间戳 → pending 误变真，必须重钉 updated_at =
    # 本次发布时间戳。陷阱：expire_on_commit=False 下重赋同值经值相等判定为「未变更」，
    # updated_at 不进 SET、onupdate 照样覆盖——必须 flag_modified 强制该列进入 SET，
    # 显式赋值才真正胜出。
    if hasattr(resource, "last_publish_status"):
        resource.last_publish_status = "partial" if fail_count else None
        # republish-failed-nodes 方案 B（D10）：partial 同步落逐节点失败明细
        # （与静态资源 last_publish_detail 同构：{total, success, failed, failed_nodes, route}），
        # 全部成功清 NULL——卡片页打开即见具体失败节点，无需进预览。
        if hasattr(resource, "last_publish_detail"):
            resource.last_publish_detail = (
                _build_publish_detail(results, success_count, fail_count) if fail_count else None
            )
        if publish_ts is not None and hasattr(resource, "updated_at"):
            resource.updated_at = publish_ts
            flag_modified(resource, "updated_at")
        await db.commit()

    return build_publish_response(results, success_count, fail_count, len(active_nodes), display_name, new_version)


async def list_config_versions(
    db: AsyncSession,
    *,
    resource_type: str,
    resource_id: int,
    current_version: Optional[int] = None,
) -> ConfigVersionListResponse:
    """按版本号倒序列出资源配置版本。"""
    result = await db.execute(
        select(ConfigVersion)
        .where(ConfigVersion.resource_type == resource_type, ConfigVersion.resource_id == resource_id)
        .order_by(ConfigVersion.version.desc())
    )
    versions = result.scalars().all()
    return ConfigVersionListResponse(
        total=len(versions),
        items=[ConfigVersionResponse.model_validate(v) for v in versions],
        current_version=current_version,
    )


async def delete_config_version(
    db: AsyncSession,
    *,
    resource_type: str,
    resource_id: int,
    history_id: int,
    detail: str = "历史版本不存在",
) -> None:
    """删除一条配置版本（不存在则 404）。"""
    config_version = await get_or_404(
        db, ConfigVersion,
        id=history_id, resource_type=resource_type, resource_id=resource_id,
        detail=detail,
    )
    await db.delete(config_version)
    await db.commit()


async def get_active_nodes(
    cluster_id: int,
    db: AsyncSession,
    node_ids: Optional[list[int]] = None,
    status: int = 1,
) -> list[Node]:
    """Query active nodes for a cluster, optionally filtered by node_ids."""
    query = select(Node).where(Node.cluster_id == cluster_id, Node.status == status)
    if node_ids:
        query = query.where(Node.id.in_(node_ids))
    result = await db.execute(query)
    return list(result.scalars().all())


def derive_pending_publish(
    *,
    current_version: Optional[int],
    updated_at: Optional[datetime],
    published_at: Optional[datetime],
    last_publish_status: Optional[str] = None,
) -> bool:
    """pending_publish 推导单点（design D1 / upstream-publish-status spec）。

    规则：current_version 非空 && published_at 可查 && updated_at > published_at。
    published_at 为 None（版本历史被删光，publish-map 回查落空）时恒 False，
    MUST NOT 对 None 执行时间比较（Python ``updated_at > None`` 会 TypeError）。
    last_publish_status（'partial'）是前端四态判定的另一输入、与本布尔正交
    （判定顺序：未发布 → 待发布 → 部分失败 → 已发布，publish-status-unify
    2026-11-13 反转：内容已变后「待发布」优先于 partial），此处仅作显式入参以
    固定调用点上下文，不参与推导。两个上游列表端点 MUST 经本函数推导，
    禁止各自实现（单一事实源）。
    """
    if not current_version or published_at is None or updated_at is None:
        return False
    return updated_at > published_at


async def load_publish_time_map(
    db: AsyncSession,
    resource_type: str,
    resource_ids: list,
) -> dict:
    """批量回查各资源最近发布时间（max(ConfigVersion.created_at)，publish-map 单点）。

    返回 {resource_id: latest_created_at}；无任何版本记录的资源不在 map 中
    （取用方 get 到 None，即「版本历史被删光」的守卫输入）。
    """
    if not resource_ids:
        return {}
    result = await db.execute(
        select(
            ConfigVersion.resource_id,
            func.max(ConfigVersion.created_at).label("latest_ts"),
        ).where(
            ConfigVersion.resource_type == resource_type,
            ConfigVersion.resource_id.in_(resource_ids),
        ).group_by(ConfigVersion.resource_id)
    )
    return {r.resource_id: r.latest_ts for r in result.all()}


async def _create_config_version(
    db: AsyncSession,
    resource_type: str,
    resource_id: int,
    cluster_id: int,
    config_data: dict,
    entity: Any,
    edge_data: Any = None,
) -> tuple:
    """创建版本记录，返回 (新版本号, 本次发布时间戳 created_at)。

    created_at 在构造期显式生成（而非依赖 flush 期 default），同一时间戳同时用于：
    - ConfigVersion.created_at（列表端点 published_at 回查源）；
    - entity.updated_at 显式对齐（design D1：发布后 updated_at == 发布时间戳 →
      pending_publish 恒 False；显式赋值优先于 onupdate；无 updated_at 列的模型
      如 StreamProxy/SslCertificate 经 hasattr 跳过，MUST NOT 报错）；
    - publish_resource 的 partial 写回重钉（一次发布动作只有一个发布时间戳）。
    """
    version_result = await db.execute(
        select(func.max(ConfigVersion.version)).where(
            ConfigVersion.resource_type == resource_type,
            ConfigVersion.resource_id == resource_id,
        )
    )
    latest_version = version_result.scalar() or 0
    new_version = latest_version + 1

    created_at = datetime.utcnow()
    config_version = ConfigVersion(
        cluster_id=cluster_id,
        resource_type=resource_type,
        resource_id=resource_id,
        version=new_version,
        config=json.dumps(config_data, ensure_ascii=False),
        # 实发载荷留痕（config-drift-detection D1）：漂移检测基线。显式 JSON
        # 序列化（#48 TEXT-JSON 铁律）；非结构化载荷兜底 str()，None → NULL。
        edge_payload=(
            json.dumps(edge_data, ensure_ascii=False)
            if isinstance(edge_data, (dict, list))
            else (None if edge_data is None else str(edge_data))
        ),
        created_at=created_at,
    )
    db.add(config_version)
    entity.current_version = new_version
    if hasattr(entity, "updated_at"):
        entity.updated_at = created_at
    await db.commit()
    return new_version, created_at


async def create_config_version(
    db: AsyncSession,
    resource_type: str,
    resource_id: int,
    cluster_id: int,
    config_data: dict,
    entity: Any,
) -> int:
    """Increment version, create ConfigVersion record, and return new version number.

    Args:
        db: Database session.
        resource_type: e.g. 'route', 'upstream', 'plugin_config', 'global_rule', 'plugin_metadata'.
        resource_id: ID of the resource.
        cluster_id: Cluster ID.
        config_data: Serialized config dict to store in ConfigVersion.
        entity: The SQLAlchemy model instance (sets entity.current_version).

    Returns:
        The new version number.
    """
    new_version, _created_at = await _create_config_version(
        db, resource_type, resource_id, cluster_id, config_data, entity
    )
    return new_version


def mark_route(node_result: dict, client: EdgeClient) -> None:
    """在该节点使用的 EdgeClient 实例上判定实际路由，写入逐节点结果。

    判定源必须是该实例（_apply_relay 改写后的 relay_target / edge_url），
    而非另行查注册表，避免与实际请求路径分歧。失败节点也要带 route，
    故调用点须在请求发起前。直连且原因可解释（区域禁用/IP 歧义）时附
    route_state/route_detail（2026-11-13 C②），未挂区域等常态不带。
    """
    if client.relay_target:
        node_result["route"] = "relay"
        node_result["relay_via"] = client.edge_url
    else:
        node_result["route"] = "direct"
        if client.relay_state in ("ambiguous", "disabled"):
            node_result["route_state"] = client.relay_state
            if client.relay_detail:
                node_result["route_detail"] = client.relay_detail


async def delete_on_nodes(
    cluster_id: int,
    active_nodes: list[Node],
    edge_uuid: str,
    edge_delete_fn: Callable[[EdgeClient, str], Any],
) -> list[dict]:
    """Delete a resource from multiple Edge nodes.

    Args:
        cluster_id: Cluster ID.
        active_nodes: List of nodes to delete from.
        edge_uuid: Edge UUID of the resource to delete.
        edge_delete_fn: Function like `client.delete_route(edge_uuid)`.

    Returns:
        List of result dicts with node, scope, status, and optional error.
    """
    if not active_nodes:
        return [{"scope": "edge", "status": "skipped", "message": "集群中没有活跃的 Edge 节点"}]

    results: list[dict] = []
    for node in active_nodes:
        node_result: dict[str, Any] = {
            "node": f"{node.ip}:{node.management_port}",
            "scope": "edge",
            "status": "pending",
        }
        try:
            # 单跳卸载（design 决策 2）：构造/mark_route 留事件循环，仅
            # edge_delete_fn 的阻塞网络调用进线程；异常经 to_thread 原样透传，
            # 既有 except 分支不变。线程闭包内禁止触碰请求级 db 会话。
            client = EdgeClient(cluster_id, node_ip=node.ip, node_port=node.management_port)
            mark_route(node_result, client)
            response = await asyncio.to_thread(edge_delete_fn, client, edge_uuid)
            node_result["status"] = "success"
            node_result["response"] = response
        except (EdgeConnectionError, EdgeAPIError, MetadataLegError) as e:
            node_result["status"] = "failed"
            node_result["error"] = str(e)
        results.append(node_result)

    ok_count = sum(1 for r in results if r["status"] == "success")
    logger.info(
        "集群 %s 资源删除下发完成: 成功 %d / 失败 %d / 共 %d 节点",
        cluster_id, ok_count, len(results) - ok_count, len(results),
    )
    return results


async def publish_to_nodes(
    cluster_id: int,
    active_nodes: list[Node],
    edge_data: dict,
        publish_fn: Callable[[EdgeClient], Any],
    log_fn: Optional[Callable[[dict, Any, Optional[Exception], Optional[bytes]], None]] = None,
    post_publish_fn: Optional[Callable[[EdgeClient], Any]] = None,
    post_log_fn: Optional[Callable[[dict, Any, Optional[Exception], Optional[bytes]], None]] = None,
) -> tuple[list[dict], int, int]:
    """Publish resource data to multiple Edge nodes.

    Handles: node iteration, EdgeClient creation, body encryption,
    Edge API call, error handling, and optional logging.

    Args:
        cluster_id: Cluster ID.
        active_nodes: List of nodes to publish to.
        edge_data: Data dict to send (used for encryption).
        publish_fn: Async callable `async def fn(client: EdgeClient) -> response`.
        log_fn: Optional callback `fn(node_result, response, error, encrypted)` for
                resource-specific logging after each node result.
        post_publish_fn: Optional callback `fn(client)` called after successful
                publish on each node, for post-publish actions like reload.
        post_log_fn: Optional callback `fn(node_result, response, error, encrypted)`
                for logging the post-publish action result.

    Returns:
        Tuple of (results list, success_count, fail_count).
    """
    results: list[dict] = []
    success_count = 0
    fail_count = 0

    for node in active_nodes:
        node_result: dict[str, Any] = {
            "node": f"{node.ip}:{node.management_port}",
            "status": "pending",
        }
        try:
            # 两跳形态（design 决策 2 方案 B）：构造/mark_route/_encrypt 与日志
            # 全部留在事件循环，仅真正的阻塞网络调用进线程——线程闭包内禁止
            # 触碰请求级 db 会话（当前 8 处 publish_fn/post_publish_fn 均为纯
            # client 调用；未来新增依赖 db 的钩子须重新评估边界）。
            client = EdgeClient(cluster_id, node_ip=node.ip, node_port=node.management_port)
            mark_route(node_result, client)
            encrypted = client._encrypt(json.dumps(edge_data).encode())

            # hop1：publish_fn 网络调用进线程
            response = await asyncio.to_thread(publish_fn, client)

            node_result["status"] = "success"
            node_result["response"] = response
            success_count += 1

            if log_fn:
                log_fn(node_result, response, None, encrypted)

            if post_publish_fn:
                # hop2：post_publish_fn 网络调用进线程（log_fn/post_log_fn 保序
                # 夹在两跳之间，留在事件循环；post 失败的既有 quirk——先计
                # success 再计 fail、log_fn 调用两次——原样保留）
                post_response = await asyncio.to_thread(post_publish_fn, client)
                node_result["post_action"] = "ok"
                if post_log_fn:
                    post_log_fn(node_result, post_response, None, None)

        except (EdgeConnectionError, EdgeAPIError, MetadataLegError) as e:
            node_result["status"] = "failed"
            node_result["error"] = str(e)
            fail_count += 1

            if log_fn:
                log_fn(node_result, None, e, None)

            if post_publish_fn and node_result.get("post_action") != "ok":
                if post_log_fn:
                    post_log_fn(node_result, None, e, None)

        results.append(node_result)

    return results, success_count, fail_count


def _build_publish_detail(results: list[dict], success_count: int, fail_count: int) -> str:
    """上次发布逐节点失败明细 JSON（republish-failed-nodes 方案 B，D10）。

    形态与静态资源页 ``last_publish_detail`` 同构：``{total, success, failed,
    failed_nodes: [{node, error}], route}``（省去静态资源特有的 node_results）。
    仅在 ``fail_count > 0`` 时被调用；JSON 字符串直接落 TEXT 列。
    """
    failed_nodes = [
        {"node": r.get("node") or "", "error": r.get("error") or ""}
        for r in results
        if r.get("status") == "failed"
    ]
    detail = {
        "total": len(results),
        "success": success_count,
        "failed": fail_count,
        "failed_nodes": failed_nodes,
        "route": next((r.get("route") for r in results if r.get("route")), None),
    }
    return json.dumps(detail, ensure_ascii=False)


def build_publish_response(
    results: list[dict],
    success_count: int,
    fail_count: int,
    total_nodes: int,
    resource_name: str = "",
    version: Optional[int] = None,
) -> dict:
    """Build a standardized publish response dict."""
    base: dict[str, Any] = {
        "results": results,
        "version": version,
    }
    if success_count == total_nodes:
        base["status"] = "ok"
        base["message"] = f"{resource_name}发布成功，已同步到 {success_count} 个节点"
    elif success_count > 0:
        base["status"] = "partial"
        base["message"] = f"{resource_name}发布完成，{success_count}/{total_nodes} 节点同步成功"
    else:
        base["status"] = "error"
        base["message"] = f"{resource_name}发布失败：无法连接到任何 edge 服务器"
    # 全域发布唯一出口（AGENTS.md #18）的单行摘要：edge_logger 走 DB/前端流不进 app.log，
    # 这里补 logging 侧留痕，排障时按 request_id 可与审计记录互查。
    logger.info(
        "发布 %s: %s (成功 %d / 失败 %d / 共 %d 节点)",
        resource_name or "资源", base["message"], success_count, fail_count, total_nodes,
    )
    return base


async def batch_load_cluster_stats(
    db: AsyncSession,
    clusters: list,
    cluster_ids: list[int],
) -> tuple[dict[int, int], dict[int, int], dict[int, int], dict[int, int], dict[int, int], dict[int, int], dict[int, int], dict[int, int], dict[int, list]]:
    """Load stats for multiple clusters in batch (8 GROUP BY queries total).

    Returns tuple of dicts keyed by cluster_id:
    (node_count, healthy_node_count, upstream_count, route_count,
     plugin_config_count, global_rule_count, static_resource_count, nodes)
    """
    if not cluster_ids:
        return {}, {}, {}, {}, {}, {}, {}, {}, {}

    # Nodes: count + health per cluster
    node_q = await db.execute(
        select(
            Node.cluster_id,
            func.count(),
            func.sum(case((Node.status == 1, 1), else_=0)),
        ).where(Node.cluster_id.in_(cluster_ids)).group_by(Node.cluster_id)
    )
    node_counts = {}
    healthy_counts = {}
    for row in node_q:
        node_counts[row[0]] = row[1] or 0
        healthy_counts[row[0]] = row[2] or 0

    # All nodes per cluster (for the detail list)
    nodes_q = await db.execute(
        select(Node).where(Node.cluster_id.in_(cluster_ids)).order_by(Node.cluster_id)
    )
    nodes_by_cluster: dict[int, list] = {}
    for n in nodes_q.scalars().all():
        nodes_by_cluster.setdefault(n.cluster_id, []).append(n)

    # Upstreams
    up_q = await db.execute(
        select(Upstream.cluster_id, func.count()).where(Upstream.cluster_id.in_(cluster_ids)).group_by(Upstream.cluster_id)
    )
    up_counts = {row[0]: row[1] or 0 for row in up_q}

    # Routes
    rt_q = await db.execute(
        select(Route.cluster_id, func.count()).where(Route.cluster_id.in_(cluster_ids)).group_by(Route.cluster_id)
    )
    rt_counts = {row[0]: row[1] or 0 for row in rt_q}

    # PluginConfigs
    pc_q = await db.execute(
        select(PluginConfig.cluster_id, func.count()).where(PluginConfig.cluster_id.in_(cluster_ids)).group_by(PluginConfig.cluster_id)
    )
    pc_counts = {row[0]: row[1] or 0 for row in pc_q}

    # GlobalRules
    gr_q = await db.execute(
        select(GlobalRule.cluster_id, func.count()).where(GlobalRule.cluster_id.in_(cluster_ids)).group_by(GlobalRule.cluster_id)
    )
    gr_counts = {row[0]: row[1] or 0 for row in gr_q}

    # StaticResources
    sr_q = await db.execute(
        select(StaticResource.cluster_id, func.count()).where(StaticResource.cluster_id.in_(cluster_ids)).group_by(StaticResource.cluster_id)
    )
    sr_counts = {row[0]: row[1] or 0 for row in sr_q}

    # PluginMetadata
    pm_q = await db.execute(
        select(PluginMetadata.cluster_id, func.count()).where(PluginMetadata.cluster_id.in_(cluster_ids)).group_by(PluginMetadata.cluster_id)
    )
    pm_counts = {row[0]: row[1] or 0 for row in pm_q}

    return (node_counts, healthy_counts, up_counts, rt_counts, pc_counts, gr_counts, sr_counts, pm_counts, nodes_by_cluster)
