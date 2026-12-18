"""metrics_* 旧表（ESAPM exporter）指标查询翻译层（metrics-dual-schema）。

数据形态（与历史 `samples_v2 + time_series_v2` 同构）：
- ``metrics_samples``：metric_name, fingerprint, timestamp_ms(ms), value
- ``metrics_indexes``：metric_name, fingerprint, timestamp_ms, labels(JSON), temporality

翻译约定：
- ``metrics_indexes`` 是 ReplacingMergeTree（未合并重复行会让 JOIN 翻倍）→ 必须先按
  (metric_name, fingerprint) 聚合取 ``argMax(labels/temporality, timestamp_ms)`` 去重
- 标签经 ``JSONExtractString(labels, 'key')`` 读取；``ip`` 优先取 ``labels.ip``，
  缺省取 ``labels.service_instance_id`` 冒号前的 host 部分
- 时间：``timestamp_ms`` 毫秒；分桶用 ``fromUnixTimestamp64Milli`` / ``intDiv(..., 1000)``
- 逐序列分组键：``fingerprint``（等价 OTel 的 Attributes）
- counter 判定链：temporality='Cumulative' → labels.__temporality__='Cumulative'
  → 指标名 ``_total`` 后缀 → 已知 counter 名单
- 直方图（histogram）类指标无对应表：返回既有空响应形态，由前端按能力位显示占位

所有函数经 ``app.services.metrics_service.execute_query``（模块属性）执行查询，
保持与 OTel 模式同一测试拦截点与失败语义（查询失败返回 None/空结果）。
"""

from __future__ import annotations

import logging
from typing import Any

from app.services import metrics_service as ms

logger = logging.getLogger(__name__)

# 无 _total 后缀但语义是累计计数器的已知指标（OTel sum；随 exporter 实际清单校准）
KNOWN_COUNTER_METRICS: frozenset[str] = frozenset({"edge_bandwidth", "edge_http_status"})


# ── SQL 片段 ───────────────────────────────────────────────────────────


def _tables() -> tuple[str, str]:
    schema = ms.active_schema()
    return schema.samples_table, schema.index_table


def _dedup_index_sql(index_table: str) -> str:
    """去重后的标签表子查询（ReplacingMergeTree 重复行安全）。"""
    return (
        f"(SELECT metric_name, fingerprint, "
        f"argMax(labels, timestamp_ms) AS labels, "
        f"argMax(temporality, timestamp_ms) AS temporality "
        f"FROM {index_table} GROUP BY metric_name, fingerprint)"
    )


def _from_join(samples: str, index: str) -> str:
    return (
        f"FROM {samples} AS s "
        f"LEFT JOIN {_dedup_index_sql(index)} AS i "
        f"ON s.metric_name = i.metric_name AND s.fingerprint = i.fingerprint"
    )


def _ip_expr(alias: str = "i") -> str:
    """ip 标签兜底：优先 labels.ip，空则取 labels.service_instance_id 的 host 部分。"""
    return (
        f"if(JSONExtractString({alias}.labels, 'ip') != '', "
        f"JSONExtractString({alias}.labels, 'ip'), "
        f"splitByChar(':', JSONExtractString({alias}.labels, 'service_instance_id'))[1])"
    )


def _attr_expr(key: str, alias: str = "i") -> str:
    if key == "ip":
        return _ip_expr(alias)
    return f"JSONExtractString({alias}.labels, '{key}')"


def _ip_where(ips: list[str] | None, params: dict[str, Any]) -> str:
    if ips is None:
        return ""
    params["ips"] = ips
    return f" AND {_ip_expr()} IN %(ips)s"


def _label_where(label: str | None, params: dict[str, Any]) -> str:
    if label and ":" in label:
        key, val = label.split(":", 1)
        if ms._LABEL_KEY_PATTERN.match(key):
            params["label_val"] = val
            return f" AND {_attr_expr(key)} = %(label_val)s"
    return ""


def _since_ms(since_expr: str = "%(since)s") -> str:
    return f"s.timestamp_ms > (toUnixTimestamp(now()) - {since_expr}) * 1000"


def _bucket_expr(interval_sec: int) -> str:
    return (
        f"toUnixTimestamp(toStartOfInterval("
        f"toDateTime(intDiv(s.timestamp_ms, 1000)), INTERVAL {interval_sec} SECOND))"
    )


def _is_counter(metric_name: str, index_table: str) -> bool:
    """counter 判定链：temporality 列 → __temporality__ 标签 → _total 后缀 → 已知名单。"""
    rows = ms.execute_query(
        f"SELECT 1 FROM {_dedup_index_sql(index_table)} AS i "
        f"WHERE i.metric_name = %(name)s AND ("
        f"i.temporality = 'Cumulative' "
        f"OR JSONExtractString(i.labels, '__temporality__') = 'Cumulative') LIMIT 1",
        {"name": metric_name},
    )
    if rows:
        return True
    if metric_name.endswith("_total"):
        return True
    return metric_name in KNOWN_COUNTER_METRICS


# ── 指标名称 / 时序 ────────────────────────────────────────────────────


def query_metric_names() -> list[str]:
    samples, _index = _tables()
    rows = ms.execute_query(
        f"SELECT DISTINCT metric_name FROM {samples} ORDER BY metric_name"
    )
    if rows is None:
        return []
    return [r[0] for r in rows]


def query_time_series(
    metric_name: str,
    since: str = "1h",
    interval: str = "5m",
    label: str | None = None,
    ips: list[str] | None = None,
) -> list[dict[str, Any]]:
    since_sec = ms._parse_since_seconds(since)
    interval_sec = ms._parse_interval_seconds(interval)
    samples, index = _tables()
    is_counter_val = _is_counter(metric_name, index)

    params: dict[str, Any] = {"name": metric_name, "since": since_sec}
    label_where = _label_where(label, params)
    ip_where = _ip_where(ips, params)
    from_join = _from_join(samples, index)
    bucket_expr = _bucket_expr(interval_sec)

    if is_counter_val:
        sql = f"""
            SELECT
                bucket,
                greatest((s_last - prev_last) / greatest((t_last - prev_t_last) / 1000.0, 1.0), 0) AS rate_val,
                sample_count
            FROM (
                SELECT
                    bucket,
                    s_last,
                    t_last,
                    sample_count,
                    lagInFrame(s_last, 1, s_last) OVER (ORDER BY bucket ASC) AS prev_last,
                    lagInFrame(t_last, 1, t_last) OVER (ORDER BY bucket ASC) AS prev_t_last
                FROM (
                    SELECT
                        bucket,
                        sum(v_last) AS s_last,
                        max(t_last) AS t_last,
                        sum(cnt) AS sample_count
                    FROM (
                        SELECT
                            {bucket_expr} AS bucket,
                            s.fingerprint AS fingerprint,
                            argMax(s.value, s.timestamp_ms) AS v_last,
                            max(s.timestamp_ms) AS t_last,
                            count(*) AS cnt
                        {from_join}
                        WHERE s.metric_name = %(name)s
                          AND {_since_ms()}
                          {label_where}
                          {ip_where}
                        GROUP BY bucket, s.fingerprint
                    )
                    GROUP BY bucket
                    ORDER BY bucket
                )
            )
            ORDER BY bucket
        """
        rows = ms.execute_query(sql, params)
        if rows is None:
            return []
        return [
            {
                "metric_name": metric_name,
                "timestamp": r[0],
                "avg": max(float(r[1]), 0.0) if r[1] is not None else 0.0,
                "sample_count": r[2],
                "unit": "/s",
            }
            for r in rows
            if r[1] is not None
        ]

    sql = f"""
        SELECT
            {bucket_expr} AS bucket,
            avg(s.value) AS avg_val,
            max(s.value) AS max_val,
            min(s.value) AS min_val,
            argMax(s.value, s.timestamp_ms) AS last_val,
            count(*) AS sample_count
        {from_join}
        WHERE s.metric_name = %(name)s
          AND {_since_ms()}
          {label_where}
          {ip_where}
        GROUP BY bucket
        ORDER BY bucket
    """
    rows = ms.execute_query(sql, params)
    if rows is None:
        return []
    return [
        {
            "metric_name": metric_name,
            "timestamp": r[0],
            "avg": float(r[1]),
            "max": float(r[2]),
            "min": float(r[3]),
            "last": float(r[4]),
            "sample_count": r[5],
        }
        for r in rows
    ]


# ── summary / connection states ────────────────────────────────────────


def _counter_metric_cond(column: str = "s.metric_name") -> str:
    known = ", ".join(f"'{m}'" for m in sorted(KNOWN_COUNTER_METRICS))
    return f"(endsWith({column}, '_total') OR {column} IN ({known}))"


def _non_counter_metric_cond(column: str = "s.metric_name") -> str:
    known = ", ".join(f"'{m}'" for m in sorted(KNOWN_COUNTER_METRICS))
    return f"NOT endsWith({column}, '_total') AND {column} NOT IN ({known})"


def query_summary(window_sec: int = 300) -> tuple[dict[str, float], bool]:
    samples, index = _tables()
    from_join = _from_join(samples, index)
    result: dict[str, float] = {}
    source_ok = False

    gauge_rows = ms.execute_query(f"""
        SELECT metric_name, sum(latest) AS latest_value
        FROM (
            SELECT
                s.metric_name AS metric_name,
                s.fingerprint AS fingerprint,
                argMax(s.value, s.timestamp_ms) AS latest
            {from_join}
            WHERE s.timestamp_ms > (toUnixTimestamp(now()) - {window_sec}) * 1000
              AND {_non_counter_metric_cond()}
              AND (s.metric_name != 'edge_nginx_http_current_connections'
                   OR JSONExtractString(i.labels, 'state') = 'active')
            GROUP BY s.metric_name, s.fingerprint
        )
        GROUP BY metric_name
    """)
    if gauge_rows is not None:
        source_ok = True
        result.update({r[0]: float(r[1]) for r in gauge_rows})

    counter_rows = ms.execute_query(f"""
        SELECT metric_name, sum(greatest(win_inc, 0)) AS window_inc
        FROM (
            SELECT
                s.metric_name AS metric_name,
                s.fingerprint AS fingerprint,
                max(s.value) - min(s.value) AS win_inc
            {from_join}
            WHERE s.timestamp_ms > (toUnixTimestamp(now()) - {window_sec}) * 1000
              AND {_counter_metric_cond()}
            GROUP BY s.metric_name, s.fingerprint
        )
        GROUP BY metric_name
    """)
    if counter_rows is not None:
        source_ok = True
        result.update({r[0]: float(r[1]) for r in counter_rows})

    return result, source_ok


def query_connection_states(window_sec: int = 300, ips: list[str] | None = None) -> dict[str, float]:
    samples, index = _tables()
    from_join = _from_join(samples, index)
    params: dict[str, Any] = {"window": window_sec}
    ip_where = _ip_where(ips, params)
    result: dict[str, float] = {}

    rows = ms.execute_query(f"""
        SELECT state, sum(latest) AS latest_value
        FROM (
            SELECT
                s.fingerprint AS fingerprint,
                JSONExtractString(i.labels, 'state') AS state,
                argMax(s.value, s.timestamp_ms) AS latest
            {from_join}
            WHERE s.metric_name = 'edge_nginx_http_current_connections'
              AND s.timestamp_ms > (toUnixTimestamp(now()) - %(window)s) * 1000
              {ip_where}
            GROUP BY s.fingerprint, state
        )
        WHERE state NOT IN ('accepted', 'handled')
        GROUP BY state
    """, params)
    if rows:
        result.update({r[0]: float(r[1]) for r in rows if r[0]})

    delta_rows = ms.execute_query(f"""
        SELECT greatest(max(s.value) - min(s.value), 0) AS window_inc
        {from_join}
        WHERE s.metric_name = 'edge_nginx_http_current_connections'
          AND JSONExtractString(i.labels, 'state') = 'accepted'
          AND s.timestamp_ms > (toUnixTimestamp(now()) - %(window)s) * 1000
          {ip_where}
    """, params)
    if delta_rows:
        first = delta_rows[0]
        if first and first[0] is not None:
            result["accepted_delta"] = float(first[0])

    return result


# ── 路由统计 / 状态分析 / 时间对比 ─────────────────────────────────────


def query_route_stats(
    stats_type: str = "qps",
    since: str = "24h",
    limit: int = 10,
    latency_type: str = "request",
    ips: list[str] | None = None,
) -> list[dict[str, Any]]:
    if stats_type == "latency":
        # metrics_* 无直方图数据：返回既有空响应形态（前端按能力位显示占位）
        return []
    since_sec = ms._parse_since_seconds(since)
    if stats_type == "qps":
        return _query_route_qps(since_sec, limit, ips)
    if stats_type == "bandwidth":
        return _query_route_bandwidth(since_sec, limit, ips)
    if stats_type == "error_rate":
        return _query_route_error_rate(since_sec, limit, ips)
    return []


def _route_params(since_sec: int, limit: int, ips: list[str] | None) -> tuple[dict[str, Any], str]:
    params: dict[str, Any] = {"since": since_sec, "limit": limit}
    return params, _ip_where(ips, params)


def _query_route_qps(since_sec: int, limit: int, ips: list[str] | None = None) -> list[dict[str, Any]]:
    samples, index = _tables()
    params, ip_where = _route_params(since_sec, limit, ips)
    rows = ms.execute_query(f"""
        SELECT
            route_id,
            uri,
            greatest(sum(total_inc) / %(since)s, 0) AS requests_per_sec,
            greatest(sum(total_inc), 0) AS total_requests,
            sum(sample_count) AS sample_count
        FROM (
            SELECT
                JSONExtractString(i.labels, 'route') AS route_id,
                JSONExtractString(i.labels, 'matched_uri') AS uri,
                JSONExtractString(i.labels, 'code') AS code,
                s.fingerprint AS fingerprint,
                max(s.value) - min(s.value) AS total_inc,
                count(*) AS sample_count
            {_from_join(samples, index)}
            WHERE s.metric_name = 'edge_http_status'
              AND {_since_ms()}
              {ip_where}
            GROUP BY s.fingerprint, route_id, uri, code
        )
        GROUP BY route_id, uri
        ORDER BY requests_per_sec DESC
        LIMIT %(limit)s
    """, params)
    if rows is None:
        return []
    return [
        {
            "route_id": r[0],
            "uri": r[1],
            "requests_per_sec": float(r[2]),
            "total_requests": int(r[3]),
            "sample_count": int(r[4]),
        }
        for r in rows
    ]


def _query_route_bandwidth(since_sec: int, limit: int, ips: list[str] | None = None) -> list[dict[str, Any]]:
    samples, index = _tables()
    params, ip_where = _route_params(since_sec, limit, ips)
    rows = ms.execute_query(f"""
        SELECT
            route_id,
            uri,
            direction,
            greatest(sum(total_inc) / %(since)s, 0) AS bytes_per_sec,
            greatest(sum(total_inc), 0) AS total_bytes
        FROM (
            SELECT
                JSONExtractString(i.labels, 'route') AS route_id,
                JSONExtractString(i.labels, 'matched_uri') AS uri,
                JSONExtractString(i.labels, 'type') AS direction,
                s.fingerprint AS fingerprint,
                max(s.value) - min(s.value) AS total_inc
            {_from_join(samples, index)}
            WHERE s.metric_name = 'edge_bandwidth'
              AND {_since_ms()}
              {ip_where}
            GROUP BY s.fingerprint, route_id, uri, direction
        )
        GROUP BY route_id, uri, direction
        ORDER BY total_bytes DESC
        LIMIT %(limit)s
    """, params)
    if rows is None:
        return []
    return [
        {
            "route_id": r[0],
            "uri": r[1],
            "direction": r[2],
            "bytes_per_sec": float(r[3]),
            "total_bytes": int(r[4]),
        }
        for r in rows
    ]


def _query_route_error_rate(since_sec: int, limit: int, ips: list[str] | None = None) -> list[dict[str, Any]]:
    samples, index = _tables()
    params, ip_where = _route_params(since_sec, limit, ips)
    rows = ms.execute_query(f"""
        SELECT
            route_id,
            uri,
            sumIf(inc, startsWith(code, '4')) AS client_errors,
            sumIf(inc, startsWith(code, '5')) AS server_errors,
            sum(inc) AS total_requests,
            sum(sample_count) AS sample_count
        FROM (
            SELECT
                JSONExtractString(i.labels, 'route') AS route_id,
                JSONExtractString(i.labels, 'matched_uri') AS uri,
                JSONExtractString(i.labels, 'code') AS code,
                s.fingerprint AS fingerprint,
                max(s.value) - min(s.value) AS inc,
                count(*) AS sample_count
            {_from_join(samples, index)}
            WHERE s.metric_name = 'edge_http_status'
              AND {_since_ms()}
              {ip_where}
            GROUP BY s.fingerprint, route_id, uri, code
        )
        GROUP BY route_id, uri
        HAVING total_requests > 0
        ORDER BY client_errors + server_errors DESC
        LIMIT %(limit)s
    """, params)
    if rows is None:
        return []
    return [
        {
            "route_id": r[0],
            "uri": r[1],
            "client_errors": int(r[2]),
            "server_errors": int(r[3]),
            "total_requests": int(r[4]),
            "error_rate_pct": round((int(r[2]) + int(r[3])) * 100.0 / int(r[4]), 2) if int(r[4]) > 0 else 0.0,
            "sample_count": int(r[5]),
        }
        for r in rows
    ]


def query_status_analysis(since: str = "24h", ips: list[str] | None = None) -> list[dict[str, Any]]:
    since_sec = ms._parse_since_seconds(since)
    samples, index = _tables()
    params: dict[str, Any] = {"since": since_sec}
    ip_where = _ip_where(ips, params)
    rows = ms.execute_query(f"""
        SELECT
            status_class,
            sum(inc) AS request_count
        FROM (
            SELECT
                multiIf(
                    startsWith(JSONExtractString(i.labels, 'code'), '2'), '2xx',
                    startsWith(JSONExtractString(i.labels, 'code'), '3'), '3xx',
                    startsWith(JSONExtractString(i.labels, 'code'), '4'), '4xx',
                    startsWith(JSONExtractString(i.labels, 'code'), '5'), '5xx',
                    '其他'
                ) AS status_class,
                s.fingerprint AS fingerprint,
                max(s.value) - min(s.value) AS inc
            {_from_join(samples, index)}
            WHERE s.metric_name = 'edge_http_status'
              AND {_since_ms()}
              {ip_where}
            GROUP BY s.fingerprint, status_class
        )
        GROUP BY status_class
        HAVING request_count > 0
        ORDER BY request_count DESC
    """, params)
    if rows is None:
        return []
    total = sum(int(r[1]) for r in rows)
    return [
        {
            "status_class": r[0],
            "request_count": int(r[1]),
            "percentage": round(int(r[1]) * 100.0 / total, 2) if total > 0 else 0.0,
        }
        for r in rows
    ]


def query_time_comparison(
    comparison_type: str = "day_over_day",
    days: int = 7,
    ips: list[str] | None = None,
) -> dict[str, Any] | list[dict[str, Any]]:
    if comparison_type == "day_over_day":
        return _query_day_over_day(ips)
    if comparison_type == "hourly_distribution":
        return _query_hourly_distribution(days, ips)
    if comparison_type == "week_over_week":
        return _query_week_over_week(ips)
    return {}


def _day_count_rows(where_sql: str, ips: list[str] | None) -> list[Any] | None:
    samples, index = _tables()
    params: dict[str, Any] = {}
    ip_where = _ip_where(ips, params)
    return ms.execute_query(f"""
        SELECT sum(inc) AS request_count, sum(sample_count) AS sample_count
        FROM (
            SELECT
                JSONExtractString(i.labels, 'route') AS route_id,
                JSONExtractString(i.labels, 'code') AS code,
                s.fingerprint AS fingerprint,
                max(s.value) - min(s.value) AS inc,
                count(*) AS sample_count
            {_from_join(samples, index)}
            WHERE s.metric_name = 'edge_http_status'
              {where_sql}
              {ip_where}
            GROUP BY s.fingerprint, route_id, code
        )
    """, params)


def _query_day_over_day(ips: list[str] | None = None) -> dict[str, Any]:
    today_rows = _day_count_rows(
        "AND s.timestamp_ms > toUnixTimestamp(toStartOfDay(now())) * 1000", ips
    )
    yesterday_rows = _day_count_rows(
        "AND s.timestamp_ms > (toUnixTimestamp(toStartOfDay(now())) - 86400) * 1000 "
        "AND s.timestamp_ms <= toUnixTimestamp(toStartOfDay(now())) * 1000",
        ips,
    )
    today_count = int(today_rows[0][0]) if today_rows and today_rows[0][0] else 0
    today_samples = int(today_rows[0][1]) if today_rows else 0
    yesterday_count = int(yesterday_rows[0][0]) if yesterday_rows and yesterday_rows[0][0] else 0
    yesterday_samples = int(yesterday_rows[0][1]) if yesterday_rows else 0
    change_rate = 0.0
    if yesterday_count > 0:
        change_rate = round((today_count - yesterday_count) * 100.0 / yesterday_count, 2)
    expected_samples = 1440
    data_quality = "complete" if today_samples >= expected_samples * 0.9 else "partial"
    return {
        "today_requests": today_count,
        "yesterday_requests": yesterday_count,
        "change_rate": change_rate,
        "data_quality": data_quality,
        "today_sample_count": today_samples,
        "yesterday_sample_count": yesterday_samples,
    }


def _query_hourly_distribution(days: int, ips: list[str] | None = None) -> list[dict[str, Any]]:
    samples, index = _tables()
    params: dict[str, Any] = {"days": days}
    ip_where = _ip_where(ips, params)
    rows = ms.execute_query(f"""
        SELECT
            toHour(fromUnixTimestamp64Milli(s.timestamp_ms)) AS hour_of_day,
            toDayOfWeek(fromUnixTimestamp64Milli(s.timestamp_ms)) AS day_of_week,
            max(s.value) - min(s.value) AS request_count
        {_from_join(samples, index)}
        WHERE s.metric_name = 'edge_http_status'
          AND s.timestamp_ms > (toUnixTimestamp(now()) - %(days)s * 86400) * 1000
          {ip_where}
        GROUP BY hour_of_day, day_of_week
        ORDER BY day_of_week, hour_of_day
    """, params)
    if rows is None:
        return []
    return [
        {
            "hour_of_day": int(r[0]),
            "day_of_week": int(r[1]),
            "request_count": int(r[2]),
        }
        for r in rows
    ]


def _query_week_over_week(ips: list[str] | None = None) -> dict[str, Any]:
    this_week_rows = _day_count_rows(
        "AND s.timestamp_ms > toUnixTimestamp(toStartOfWeek(now())) * 1000", ips
    )
    last_week_rows = _day_count_rows(
        "AND s.timestamp_ms > (toUnixTimestamp(toStartOfWeek(now())) - 7 * 86400) * 1000 "
        "AND s.timestamp_ms <= toUnixTimestamp(toStartOfWeek(now())) * 1000",
        ips,
    )
    this_week_count = int(this_week_rows[0][0]) if this_week_rows and this_week_rows[0][0] else 0
    this_week_samples = int(this_week_rows[0][1]) if this_week_rows else 0
    last_week_count = int(last_week_rows[0][0]) if last_week_rows and last_week_rows[0][0] else 0
    last_week_samples = int(last_week_rows[0][1]) if last_week_rows else 0
    change_rate = 0.0
    if last_week_count > 0:
        change_rate = round((this_week_count - last_week_count) * 100.0 / last_week_count, 2)
    expected_samples = 10080
    data_quality = "complete" if this_week_samples >= expected_samples * 0.9 else "partial"
    return {
        "this_week_requests": this_week_count,
        "last_week_requests": last_week_count,
        "change_rate": change_rate,
        "data_quality": data_quality,
        "this_week_sample_count": this_week_samples,
        "last_week_sample_count": last_week_samples,
    }


# ── 节点健康 / 未纳管 IP ───────────────────────────────────────────────


def query_node_health(
    health_type: str = "status",
    status_filter: str | None = None,
    ips: list[str] | None = None,
) -> list[dict[str, Any]]:
    if health_type == "status":
        return _query_node_status(status_filter, ips)
    if health_type == "resource":
        return _query_resource_usage(ips)
    return []


def _query_node_status(status_filter: str | None = None, ips: list[str] | None = None) -> list[dict[str, Any]]:
    samples, index = _tables()
    params: dict[str, Any] = {}
    ip_where = _ip_where(ips, params)
    rows = ms.execute_query(f"""
        SELECT
            {_ip_expr()} AS node_ip,
            argMax(s.value, s.timestamp_ms) AS status,
            max(fromUnixTimestamp64Milli(s.timestamp_ms)) AS last_seen,
            toUnixTimestamp(max(fromUnixTimestamp64Milli(s.timestamp_ms))) AS last_seen_ts
        {_from_join(samples, index)}
        WHERE s.metric_name = 'up'
          {ip_where}
        GROUP BY node_ip
        ORDER BY status ASC, last_seen DESC
    """, params)
    if rows is None:
        return []
    result = [
        {
            "node_ip": r[0],
            "status": int(r[1]),
            "last_seen": str(r[2]),
            "last_seen_ts": int(r[3]),
        }
        for r in rows
    ]
    if status_filter == "unhealthy":
        result = [r for r in result if r["status"] == 0]
    elif status_filter == "healthy":
        result = [r for r in result if r["status"] == 1]
    return result


def _query_resource_usage(ips: list[str] | None = None) -> list[dict[str, Any]]:
    samples, index = _tables()
    params: dict[str, Any] = {}
    ip_where = _ip_where(ips, params)
    rows = ms.execute_query(f"""
        SELECT
            JSONExtractString(i.labels, 'name') AS dict_name,
            {_ip_expr()} AS node_ip,
            argMax(
                CASE WHEN s.metric_name = 'edge_shared_dict_capacity_bytes' THEN s.value END,
                s.timestamp_ms
            ) AS capacity_bytes,
            argMax(
                CASE WHEN s.metric_name = 'edge_shared_dict_free_space_bytes' THEN s.value END,
                s.timestamp_ms
            ) AS free_bytes
        {_from_join(samples, index)}
        WHERE s.metric_name IN ('edge_shared_dict_capacity_bytes', 'edge_shared_dict_free_space_bytes')
          {ip_where}
        GROUP BY dict_name, node_ip
    """, params)
    if rows is None:
        return []
    result = []
    for r in rows:
        capacity = float(r[2]) if r[2] else 0.0
        free = float(r[3]) if r[3] else 0.0
        usage_percent = round((capacity - free) * 100.0 / capacity, 2) if capacity > 0 else 0.0
        result.append({
            "dict_name": r[0],
            "node_ip": r[1],
            "capacity_bytes": int(capacity),
            "free_bytes": int(free),
            "usage_percent": usage_percent,
        })
    return result


def query_recent_reported_ips() -> list[tuple] | None:
    """近 24h 有上报的 ip 集合（unmanaged 筛选差集用；返回 tuple 行列表与 execute_query 同形）。"""
    samples, index = _tables()
    return ms.execute_query(f"""
        SELECT DISTINCT {_ip_expr()} AS ip
        {_from_join(samples, index)}
        WHERE s.metric_name = 'up'
          AND s.timestamp_ms > (toUnixTimestamp(now()) - 86400) * 1000
          AND {_ip_expr()} != ''
    """)


# ── 直方图类（不支持：返回既有空响应形态） ────────────────────────────


def query_avg_latency_series(
    metric_name: str,
    since: str = "1h",
    interval: str = "5m",
    latency_type: str = "request",
    ips: list[str] | None = None,
) -> dict[str, Any]:
    return {"points": [], "window_avg_ms": None}


def query_latency_bounds(
    metric_name: str,
    since: str = "1h",
    latency_type: str = "request",
    ips: list[str] | None = None,
) -> list[float]:
    return []


def query_fast_ratio_series(
    metric_name: str,
    since: str = "1h",
    interval: str = "5m",
    latency_type: str = "request",
    threshold_ms: float | None = None,
    ips: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "points": [],
        "threshold_ms": threshold_ms if threshold_ms is not None else ms.DEFAULT_FAST_RATIO_THRESHOLD_MS,
        "bounds": [],
        "window_ratio": None,
    }


def query_fast_ratio_bucket_stats(
    metric_name: str,
    since: str = "1h",
    interval: str = "5m",
    latency_type: str = "request",
    ips: list[str] | None = None,
    bounds: list[float] | None = None,
) -> dict[str, Any] | None:
    return None
