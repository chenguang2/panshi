"""指标表 schema 自动探测（metrics-dual-schema）。

按当前激活 ClickHouse 连接的数据库自动识别指标表结构：
- ``otel``：存在 ``otel_metrics_gauge`` + ``otel_metrics_sum``（``otel_metrics_histogram`` 决定直方图能力）
- ``metrics``：存在 ``metrics_samples`` + ``metrics_indexes``（ESAPM 旧表，exporter 回退后的形态）
- 两者都有：优先 ``metrics``（当前 exporter 写入的新表，避免误读残留 OTel 表）
- 皆无：``unknown``（查询退回 OTel 路径，失败由数据源横幅承担）

探测结果按 (配置版本, host, port, database) 缓存；``clickhouse_client.invalidate()``
自增版本号即触发重探（切换激活连接/改配置免重启）。
"""

from __future__ import annotations

import logging
import threading
from dataclasses import dataclass
from typing import Optional

from app.services import clickhouse_client as ch

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class MetricsSchema:
    kind: str  # "otel" | "metrics" | "unknown"
    # unknown 不误报能力缺失：由既有数据源横幅承担不可用提示
    has_histogram: bool = True
    samples_table: str = "metrics_samples"
    index_table: str = "metrics_indexes"


OTEL_SCHEMA = MetricsSchema(kind="otel", has_histogram=True)
UNKNOWN_SCHEMA = MetricsSchema(kind="unknown", has_histogram=True)

_lock = threading.Lock()
_cached_key: Optional[tuple] = None
_cached_schema: Optional[MetricsSchema] = None


def reset_cache() -> None:
    """清空探测缓存（测试用；生产经配置版本变化自然失效）。"""
    global _cached_key, _cached_schema
    with _lock:
        _cached_key = None
        _cached_schema = None


def _query(sql: str, params: dict | None = None):
    """探测查询入口（测试可 monkeypatch 隔离外部 ClickHouse）。"""
    return ch.execute_query(sql, params)


def _classify(table_names: set[str], shard_count: int = 1) -> MetricsSchema:
    """纯归类：表名集合 + 集群分片数 → MetricsSchema。"""
    names = set(table_names or ())
    has_local = {"metrics_samples", "metrics_indexes"} <= names
    has_distributed = {"metrics_samples_distributed", "metrics_indexes_distributed"} <= names
    if has_local or has_distributed:
        if has_distributed and shard_count and shard_count > 1:
            return MetricsSchema(
                kind="metrics",
                has_histogram=False,
                samples_table="metrics_samples_distributed",
                index_table="metrics_indexes_distributed",
            )
        return MetricsSchema(kind="metrics", has_histogram=False)

    if {"otel_metrics_gauge", "otel_metrics_sum"} <= names:
        return MetricsSchema(
            kind="otel",
            has_histogram="otel_metrics_histogram" in names,
        )
    return UNKNOWN_SCHEMA


def _probe_schema() -> MetricsSchema:
    """实时探测当前数据库的指标表结构（不缓存；连接失败返回 unknown）。"""
    rows = _query("SELECT name FROM system.tables WHERE database = currentDatabase()")
    if rows is None:
        return UNKNOWN_SCHEMA
    names = {r[0] for r in rows if r and r[0]}
    if not names:
        return UNKNOWN_SCHEMA

    shard_count = 1
    if {"metrics_samples_distributed", "metrics_indexes_distributed"} <= names:
        cluster_rows = _query("SELECT count(DISTINCT shard_num) FROM system.clusters")
        if cluster_rows:
            try:
                shard_count = int(cluster_rows[0][0] or 1)
            except (TypeError, ValueError):
                shard_count = 1
    return _classify(names, shard_count)


def _current_cache_key() -> tuple:
    cfg = ch._load_config()
    return (ch._config_version, cfg.get("host"), cfg.get("port"), cfg.get("database"))


def get_active_schema() -> MetricsSchema:
    """返回当前激活连接的指标 schema（带缓存，配置版本变化后重探）。"""
    global _cached_key, _cached_schema
    key = _current_cache_key()
    with _lock:
        if _cached_schema is not None and _cached_key == key:
            return _cached_schema
    schema = _probe_schema()
    with _lock:
        _cached_key = key
        _cached_schema = schema
    return schema


# 对外别名（clickhouse_config 测试连接校验复用同一归类逻辑）
classify_tables = _classify
