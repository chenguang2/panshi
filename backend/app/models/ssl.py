"""SSL Certificate model."""

import uuid
from datetime import datetime

from app.core.database import Base
from sqlalchemy import Column, Integer, String, Text, DateTime, ForeignKey, Boolean


class SslCertificate(Base):
    __tablename__ = "ps_ssl_certificate"

    id = Column(Integer, primary_key=True, autoincrement=True)
    edge_uuid = Column(String(36), nullable=False, default=lambda: str(uuid.uuid4()))
    cluster_id = Column(Integer, ForeignKey("ps_cluster.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(100), nullable=False)
    sni = Column(String(500), nullable=False)
    cert = Column(Text, nullable=False)
    private_key = Column("key", Text, nullable=False)
    cert_type = Column(String(20), nullable=False, default="server")
    ssl_protocols = Column(Text, nullable=True)
    description = Column(Text, nullable=True)
    gm = Column(Boolean, nullable=False, default=False)
    algorithm = Column(String(16), nullable=True)
    sign_cert = Column(Text, nullable=True)
    sign_key = Column(Text, nullable=True)
    is_ca = Column(Boolean, nullable=False, default=False)
    ca_cert_id = Column(Integer, ForeignKey("ps_ssl_certificate.id"), nullable=True)
    organization = Column(String(200), nullable=True)
    organizational_unit = Column(String(200), nullable=True)
    client_ca = Column(Text, nullable=True)
    client_depth = Column(Integer, nullable=True, default=1)
    skip_mtls_uri_regex = Column(Text, nullable=True)
    current_version = Column(Integer, nullable=True)
    create_method = Column(String(32), nullable=False, default="upload")
    generate_log = Column(Text, nullable=True)
    status = Column(Integer, nullable=False, default=1)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    # 注意：必须用 naive utcnow（约定 #26）。曾用 aware datetime.now(timezone.utc)，
    # SQLite 弱类型容忍，PG/asyncpg 拒绝 aware 值绑定 TIMESTAMP WITHOUT TIME ZONE → 500。
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)
    # 上次发布结果：'partial'=部分/全部节点失败（publish-status-unify）；全部成功为 NULL。
    # publish_resource/rollback_resource 既有 hasattr 能力探测单点写回，加列即自动接入。
    # 须同步注册 core/migrate.py COLUMN_MIGRATIONS（漏注册会启动 crash-loop）。
    last_publish_status = Column(String(16), nullable=True)
