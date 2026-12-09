import json as _json
from pydantic import BaseModel, Field, field_validator
from typing import Optional, List, Dict, Any, Literal
from datetime import datetime
from app.schemas._common import serialize_utc_datetime
from app.schemas.publish_detail import PublishDetailField


class TargetSchema(BaseModel):
    target: str = Field(..., max_length=255)
    weight: int = Field(default=100, ge=1, le=1000)

    class Config:
        from_attributes = True


class StreamProxyBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    listen_port: int = Field(..., ge=1, le=65535)
    load_balance: str = Field(default="weighted_roundrobin")
    hash_on: Optional[str] = None
    key: Optional[str] = None
    scheme: str = Field(default="tcp")
    description: Optional[str] = None
    timeout: Optional[Dict[str, Any]] = None
    keepalive_pool: Optional[Dict[str, Any]] = None
    checks: Optional[Dict[str, Any]] = None
    retries: Optional[int] = None
    retry_timeout: Optional[int] = None
    remote_addr: Optional[str] = None
    sni: Optional[str] = None
    ref_node_id: Optional[int] = None
    proxy_type: str = Field(default="normal")
    dns_config: Optional[Dict[str, Any]] = None
    # 四层代理「生成日志」开关（stream-proxy-log-toggle）：1 生成 / 0 不生成（默认）
    log_enabled: Optional[int] = Field(default=0, ge=0, le=1)
    status: int = Field(default=1)


class StreamProxyCreate(StreamProxyBase):
    scheme: Literal["tcp", "udp", "tls"] = "tcp"
    targets: Optional[List[TargetSchema]] = None


class StreamProxyUpdate(BaseModel):
    # name/listen_port 边界必须与 StreamProxyBase（Create/Response 共用基类）对齐：
    # Update 无界会让越界值经 PUT commit 落库，随后 StreamProxyResponse 响应校验
    # 失败 → 500，且脏行持久化、后续 GET 持续 500（B1-NEW-08 实测缺陷）。
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = None
    load_balance: Optional[str] = None
    hash_on: Optional[str] = None
    key: Optional[str] = None
    scheme: Optional[Literal["tcp", "udp", "tls"]] = None
    listen_port: Optional[int] = Field(None, ge=1, le=65535)
    ref_node_id: Optional[int] = None
    targets: Optional[List[TargetSchema]] = None
    timeout: Optional[Dict[str, Any]] = None
    keepalive_pool: Optional[Dict[str, Any]] = None
    checks: Optional[Dict[str, Any]] = None
    retries: Optional[int] = None
    retry_timeout: Optional[int] = None
    remote_addr: Optional[str] = None
    sni: Optional[str] = None
    proxy_type: Optional[str] = None
    dns_config: Optional[Dict[str, Any]] = None
    log_enabled: Optional[int] = Field(None, ge=0, le=1)
    status: Optional[int] = None


class StreamProxyResponse(StreamProxyBase):
    id: int
    edge_uuid: str
    cluster_id: int
    targets: Optional[List[Dict[str, Any]]] = None
    timeout: Optional[Dict[str, Any]] = None
    keepalive_pool: Optional[Dict[str, Any]] = None
    current_version: Optional[int] = None
    published_at: Optional[str] = None
    # 四态发布状态（stream-proxy-ux-review-fixes D2，upstream 同款）
    pending_publish: bool = False
    last_publish_status: Optional[str] = None
    # republish-failed-nodes 方案 B：上次发布逐节点失败明细（str→dict 容错）
    last_publish_detail: PublishDetailField = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None

    @field_validator("created_at", "updated_at", "published_at", mode="before")
    @classmethod
    def convert_datetime(cls, v):
        return serialize_utc_datetime(v)

    @field_validator("targets", mode="before")
    @classmethod
    def convert_targets(cls, v):
        if isinstance(v, str):
            return _json.loads(v)
        return v

    @field_validator("timeout", mode="before")
    @classmethod
    def convert_timeout(cls, v):
        if isinstance(v, str):
            return _json.loads(v)
        return v

    @field_validator("keepalive_pool", mode="before")
    @classmethod
    def convert_keepalive_pool(cls, v):
        if isinstance(v, str):
            return _json.loads(v)
        return v

    @field_validator("checks", mode="before")
    @classmethod
    def convert_checks(cls, v):
        if isinstance(v, str):
            return _json.loads(v)
        return v

    @field_validator("dns_config", mode="before")
    @classmethod
    def convert_dns_config(cls, v):
        if isinstance(v, str):
            return _json.loads(v)
        return v

    class Config:
        from_attributes = True


class DetectPortsRequest(BaseModel):
    node_id: int = Field(..., ge=1)
    exclude_proxy_id: Optional[int] = None
    exclude_port: Optional[int] = None


class PortItem(BaseModel):
    port: int
    status: str  # available | in_use | not_in_config
    used_by: Optional[str] = None
    source: Optional[str] = None  # db | edge


class DetectPortsResponse(BaseModel):
    ports: List[PortItem] = []
