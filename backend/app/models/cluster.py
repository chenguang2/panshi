from sqlalchemy import String, Integer, Boolean, DateTime, Text, ForeignKey, Column, UniqueConstraint, Index
from datetime import datetime
import uuid
from app.core.database import Base


class Cluster(Base):
    __tablename__ = "ps_cluster"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    display_name = Column(String(200), nullable=True)
    admin_url = Column(String(500), nullable=True)
    admin_key = Column(String(255), nullable=True)
    description = Column(Text, nullable=True)
    group_name = Column(String(100), nullable=True, default="")
    status = Column(Integer, nullable=False, default=1)
    creator_id = Column(Integer, nullable=True)
    current_version = Column(Integer, nullable=True)
    region_code = Column(String(32), nullable=True)  # 所属区域（relay_gateways.code）；空 = 直连区域
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class PluginEnabled(Base):
    """插件启用开关"""
    __tablename__ = "ps_plugin_enabled"

    id = Column(Integer, primary_key=True, index=True)
    plugin_name = Column(String(100), nullable=False, unique=True, index=True)
    enabled = Column(Integer, nullable=False, default=1)  # 1=启用 0=禁用
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Upstream(Base):
    __tablename__ = "ps_upstream"
    __table_args__ = (
        UniqueConstraint("cluster_id", "edge_uuid", name="uq_upstream_cluster_edge"),
    )

    id = Column(Integer, primary_key=True, index=True)
    edge_uuid = Column(String(36), nullable=False, default=lambda: str(uuid.uuid4()))
    cluster_id = Column(Integer, ForeignKey("ps_cluster.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(100), nullable=False)
    load_balance = Column(String(20), nullable=False, default="weighted_roundrobin")
    description = Column(Text, nullable=True)
    hash_on = Column(String(20), nullable=True)
    key = Column(String(100), nullable=True)
    checks = Column(Text, nullable=True)  # JSON string for health check config
    retries = Column(Integer, nullable=True)
    retry_timeout = Column(Integer, nullable=True)
    timeout = Column(Text, nullable=True)  # JSON: {"connect": N, "send": N, "read": N}
    pass_host = Column(String(20), nullable=True, default="pass")
    upstream_host = Column(String(255), nullable=True)
    scheme = Column(String(20), nullable=True, default="http")
    keepalive_pool = Column(Text, nullable=True)  # JSON: {"size": N, "idle_timeout": N, "requests": N}
    current_version = Column(Integer, nullable=True)
    # 上次发布结果：'partial'=部分/全部节点失败（design D2）；全部成功清 NULL。
    # 须同步注册 core/migrate.py COLUMN_MIGRATIONS（漏注册会启动 crash-loop）。
    last_publish_status = Column(String(16), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class UpstreamTarget(Base):
    __tablename__ = "ps_upstream_target"

    id = Column(Integer, primary_key=True, index=True)
    upstream_id = Column(Integer, ForeignKey("ps_upstream.id", ondelete="CASCADE"), nullable=False)
    target = Column(String(255), nullable=False)
    weight = Column(Integer, nullable=False, default=100)
    created_at = Column(DateTime, default=datetime.utcnow)


class Route(Base):
    __tablename__ = "ps_route"
    __table_args__ = (
        UniqueConstraint("cluster_id", "edge_uuid", name="uq_route_cluster_edge"),
    )

    id = Column(Integer, primary_key=True, index=True)
    edge_uuid = Column(String(36), nullable=False, default=lambda: str(uuid.uuid4()))
    cluster_id = Column(Integer, ForeignKey("ps_cluster.id", ondelete="CASCADE"), nullable=False, index=True)
    upstream_id = Column(Integer, ForeignKey("ps_upstream.id", ondelete="SET NULL"), nullable=True)
    name = Column(String(100), nullable=False)
    uri = Column(String(500), nullable=False)
    methods = Column(String(100), nullable=True)
    priority = Column(Integer, nullable=False, default=0)
    status = Column(Integer, nullable=False, default=1)
    description = Column(Text, nullable=True)
    current_version = Column(Integer, nullable=True)
    hosts = Column(String(500), nullable=True)
    remote_addrs = Column(String(500), nullable=True)
    vars = Column(Text, nullable=True)
    advanced_match_enabled = Column(Integer, nullable=False, default=0)
    enable_websocket = Column(Boolean, nullable=False, default=False)
    plugin_config_ids = Column(Text, nullable=True)  # JSON array of plugin_config edge_uuids
    # 上次发布结果：'partial'=部分/全部节点失败（publish-status-unify）；全部成功为 NULL。
    # publish_resource/rollback_resource 既有 hasattr 能力探测单点写回，加列即自动接入。
    # 须同步注册 core/migrate.py COLUMN_MIGRATIONS（漏注册会启动 crash-loop）。
    last_publish_status = Column(String(16), nullable=True)
    # 上次发布逐节点失败明细（republish-failed-nodes 方案 B，D10）：JSON 字符串
    # {total, success, failed, failed_nodes: [{node, error}], route}；全部成功/回滚清 NULL。
    # 写回/清除走 publish_resource/rollback_resource 的 hasattr 能力探测单点。
    # 须同步注册 core/migrate.py COLUMN_MIGRATIONS（约定 #118）。
    last_publish_detail = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class RoutePlugin(Base):
    __tablename__ = "ps_route_plugin"

    id = Column(Integer, primary_key=True, index=True)
    route_id = Column(Integer, ForeignKey("ps_route.id", ondelete="CASCADE"), nullable=False)
    plugin_name = Column(String(50), nullable=False)
    config = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Node(Base):
    __tablename__ = "ps_node"

    id = Column(Integer, primary_key=True, index=True)
    cluster_id = Column(Integer, ForeignKey("ps_cluster.id", ondelete="CASCADE"), nullable=False, index=True)
    ip = Column(String(50), nullable=False)
    service_port = Column(Integer, nullable=False, default=80)
    management_port = Column(Integer, nullable=False, default=9180)
    ssh_port = Column(Integer, nullable=True)
    edge_path = Column(String(255), nullable=False)
    openresty_path = Column(String(255), nullable=True)
    status = Column(Integer, nullable=False, default=1)
    status_detail = Column(Text, nullable=True)  # JSON: last ansible-runner execution result
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class ConfigVersion(Base):
    __tablename__ = "ps_config_version"
    # M28：(cluster_id, resource_type, resource_id) 复合索引——全库增长最快的表，
    # 所有集群域列表页按它 GROUP BY 取最新发布时间，无索引随增长退化为顺序扫描。
    __table_args__ = (
        Index("idx_config_version_resource", "cluster_id", "resource_type", "resource_id"),
    )

    id = Column(Integer, primary_key=True, index=True)
    cluster_id = Column(Integer, ForeignKey("ps_cluster.id", ondelete="CASCADE"), nullable=False)
    resource_type = Column(String(20), nullable=False)
    resource_id = Column(Integer, nullable=False)
    version = Column(Integer, nullable=False)
    config = Column(Text, nullable=False)
    # 实发 Edge 载荷（config-drift-detection D1）：漂移检测的不可变基线。
    # 发布时把 publish_resource 收到的 edge_data 原样 JSON 序列化留存；
    # 存量历史版本为 NULL → 检测降级「无法评估（基线缺失）」。
    edge_payload = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    created_by = Column(String(50), default="system")


class PluginMetadata(Base):
    __tablename__ = "ps_plugin_metadata"
    __table_args__ = (
        UniqueConstraint("cluster_id", "plugin_name", name="uq_cluster_plugin"),
    )

    id = Column(Integer, primary_key=True, index=True)
    cluster_id = Column(Integer, ForeignKey("ps_cluster.id", ondelete="CASCADE"), nullable=False)
    plugin_name = Column(String(50), nullable=False)
    config_data = Column(Text, nullable=False, default="{}")
    current_version = Column(Integer, nullable=True)
    # 上次发布结果：'partial'=部分/全部节点失败；全部成功发布/回滚清 NULL
    # （publish_resource/rollback_resource 经 hasattr 能力探测写回/清除，
    # 加列即自动接入。须同步注册 core/migrate.py COLUMN_MIGRATIONS，
    # 漏注册会启动 crash-loop——与 PluginConfig/GlobalRule 同款先例）
    last_publish_status = Column(String(16), nullable=True)
    # 上次发布逐节点失败明细（republish-failed-nodes 方案 B，D10）：JSON 字符串
    # {total, success, failed, failed_nodes: [{node, error}], route}；全部成功/回滚清 NULL。
    # 写回/清除走 publish_resource/rollback_resource 的 hasattr 能力探测单点。
    # 须同步注册 core/migrate.py COLUMN_MIGRATIONS（约定 #118）。
    last_publish_detail = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class PluginConfig(Base):
    __tablename__ = "ps_plugin_config"
    __table_args__ = (
        UniqueConstraint("cluster_id", "edge_uuid", name="uq_pc_cluster_edge"),
    )

    id = Column(Integer, primary_key=True, index=True)
    edge_uuid = Column(String(36), nullable=False, default=lambda: str(uuid.uuid4()))
    cluster_id = Column(Integer, ForeignKey("ps_cluster.id", ondelete="CASCADE"), nullable=False)
    name = Column(String(100), nullable=False)
    description = Column(Text, nullable=True)
    plugins = Column(Text, nullable=True)
    current_version = Column(Integer, nullable=True)
    # 上次发布结果：'partial'=部分/全部节点失败（plugin-config-publish-status spec D2）；
    # 全部成功清 NULL。publish_resource/rollback_resource 经 hasattr 能力探测写回/清除，
    # 加列即自动接入。须同步注册 core/migrate.py COLUMN_MIGRATIONS（漏注册会启动 crash-loop）。
    last_publish_status = Column(String(16), nullable=True)
    # 上次发布逐节点失败明细（republish-failed-nodes 方案 B，D10）：JSON 字符串
    # {total, success, failed, failed_nodes: [{node, error}], route}；全部成功/回滚清 NULL。
    # 写回/清除走 publish_resource/rollback_resource 的 hasattr 能力探测单点。
    # 须同步注册 core/migrate.py COLUMN_MIGRATIONS（约定 #118）。
    last_publish_detail = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class GlobalRule(Base):
    __tablename__ = "ps_global_rule"
    __table_args__ = (
        UniqueConstraint("cluster_id", "edge_uuid", name="uq_gr_cluster_edge"),
    )

    id = Column(Integer, primary_key=True, index=True)
    edge_uuid = Column(String(36), nullable=False, default=lambda: str(uuid.uuid4()))
    cluster_id = Column(Integer, ForeignKey("ps_cluster.id", ondelete="CASCADE"), nullable=False)
    name = Column(String(100), nullable=False)
    description = Column(Text, nullable=True)
    plugins = Column(Text, nullable=True)
    current_version = Column(Integer, nullable=True)
    # 上次发布结果：'partial'=部分/全部节点失败；全部成功为 NULL
    # （publish_resource 既有 hasattr 能力探测单点写回，加列即自动接入）
    last_publish_status = Column(String(16), nullable=True)
    # 上次发布逐节点失败明细（republish-failed-nodes 方案 B，D10）：JSON 字符串
    # {total, success, failed, failed_nodes: [{node, error}], route}；全部成功/回滚清 NULL。
    # 写回/清除走 publish_resource/rollback_resource 的 hasattr 能力探测单点。
    # 须同步注册 core/migrate.py COLUMN_MIGRATIONS（约定 #118）。
    last_publish_detail = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class StreamProxy(Base):
    """四层代理（L4 TCP/UDP Stream Proxy）配置"""
    __tablename__ = "ps_stream_proxy"
    __table_args__ = (
        UniqueConstraint("cluster_id", "listen_port", name="uq_stream_proxy_cluster_port"),
    )

    id = Column(Integer, primary_key=True, index=True)
    edge_uuid = Column(String(36), nullable=False, default=lambda: str(uuid.uuid4()))
    cluster_id = Column(Integer, ForeignKey("ps_cluster.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(100), nullable=False)
    description = Column(Text, nullable=True)
    listen_port = Column(Integer, nullable=False)
    load_balance = Column(String(20), nullable=False, default="weighted_roundrobin")
    hash_on = Column(String(20), nullable=True)           # 哈希策略（chash 时使用，固定 vars）
    key = Column(String(100), nullable=True)              # 哈希 key（chash 时固定 remote_addr）
    scheme = Column(String(10), nullable=False, default="tcp")
    targets = Column(Text, nullable=True)       # JSON: [{"target":"ip:port", "weight":100}, ...]
    timeout = Column(Text, nullable=True)        # JSON: {"connect": N, "send": N, "read": N}
    keepalive_pool = Column(Text, nullable=True) # JSON: {"size": N, "idle_timeout": N, "requests": N}
    checks = Column(Text, nullable=True)         # JSON: health check config
    retries = Column(Integer, nullable=True)     # 重试次数
    retry_timeout = Column(Integer, nullable=True) # 重试超时（秒）
    remote_addr = Column(String(100), nullable=True)  # CIDR（保留向后兼容）
    sni = Column(String(255), nullable=True)          # TLS SNI（保留向后兼容）
    ref_node_id = Column(Integer, nullable=True)      # 参考节点 ID（用于端口检测）
    proxy_type = Column(String(10), nullable=False, default="normal")  # normal / dns
    # 上次发布结果：'partial'=部分/全部节点失败；全部成功为 NULL
    # （publish_resource/rollback_resource 既有 hasattr 能力探测单点写回，加列即自动接入）
    last_publish_status = Column(String(16), nullable=True)
    # 上次发布逐节点失败明细（republish-failed-nodes 方案 B，D10）：JSON 字符串
    # {total, success, failed, failed_nodes: [{node, error}], route}；全部成功/回滚清 NULL。
    # 写回/清除走 publish_resource/rollback_resource 的 hasattr 能力探测单点。
    # 须同步注册 core/migrate.py COLUMN_MIGRATIONS（约定 #118）。
    last_publish_detail = Column(Text, nullable=True)
    dns_config = Column(Text, nullable=True)     # JSON: DNS 域名映射配置（proxy_type=dns 时使用）
    # 四层代理「生成日志」开关（stream-proxy-log-toggle）：1 = 发布载荷附
    # plugins.log_process（logs/process.stream.log）；0/NULL = 平台不发送 plugins。
    # 须同步注册 core/migrate.py COLUMN_MIGRATIONS（约定 #118）。
    log_enabled = Column(Integer, nullable=True, default=0)
    status = Column(Integer, nullable=False, default=1)
    current_version = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


