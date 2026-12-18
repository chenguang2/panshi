"""Metrics query service for ClickHouse data.

Provides high-level query functions that abstract away the OTel schema
(otel_metrics_gauge + otel_metrics_sum) and handle Counter vs Gauge distinction.
"""

import re
from typing import Any

from app.services.clickhouse_client import execute_query



def active_schema():
    """当前激活连接的指标表 schema（otel / metrics / unknown）。"""
    from app.services import metrics_schema
    return metrics_schema.get_active_schema()


def _use_legacy_schema() -> bool:
    return active_schema().kind == "metrics"


def query_recent_reported_ips():
    """近 24h 有上报的节点 IP 集合（unmanaged 筛选用；元组行列表，与 execute_query 同形）。"""
    if _use_legacy_schema():
        from app.services import metrics_legacy
        return metrics_legacy.query_recent_reported_ips()
    return execute_query(
        "SELECT DISTINCT Attributes['ip'] FROM otel_metrics_gauge "
        "WHERE MetricName = 'up' AND TimeUnix > now() - INTERVAL 86400 SECOND"
    )

# ── Helpers ────────────────────────────────────────────────────────────

_SINCE_PATTERN = re.compile(r"^(\d+)([smhd])$")
_INTERVAL_PATTERN = re.compile(r"^(\d+)([smh])$")
# label 键来自查询参数且直接拼接进 SQL（值已参数绑定、键无法绑定），
# 仅放行安全字符集：字母/数字/下划线/点/连字符。排除单引号、反斜杠、
# 空格、分号、注释符等一切可用于注入的字符。
_LABEL_KEY_PATTERN = re.compile(r"^[A-Za-z0-9_.-]+$")


def _parse_since_seconds(since: str) -> int:
    m = _SINCE_PATTERN.match(since)
    if not m:
        return 3600  # default 1h
    val, unit = int(m.group(1)), m.group(2)
    return {"s": val, "m": val * 60, "h": val * 3600, "d": val * 86400}.get(unit, 3600)


def _parse_interval_seconds(interval: str) -> int:
    m = _INTERVAL_PATTERN.match(interval)
    if not m:
        return 300  # default 5m
    val, unit = int(m.group(1)), m.group(2)
    # h：7d 档前端聚合间隔为 1h（metrics-avg-latency-card 顺手修的既有 422 缺陷）
    return {"s": val, "m": val * 60, "h": val * 3600}.get(unit, 300)


_IP_PATTERN = re.compile(r"^(\d{1,3}\.){3}\d{1,3}$")

FILTER_USAGE_HINT = "筛选参数无效，应为 cluster:{id}、node:{ip} 或 unmanaged"


def parse_filter(filter_str: str | None) -> tuple[str, str] | None:
    """解析集群/节点筛选参数（metrics-cluster-node-filter D1）。

    返回 (kind, value)：('cluster', id串) / ('node', ip) / ('unmanaged', '')；
    空值 → None（不过滤）。非法形态抛 ValueError（端点层转 400 中文报错）。
    """
    if not filter_str:
        return None
    if filter_str == "unmanaged":
        return ("unmanaged", "")
    m = re.fullmatch(r"cluster:(\d+)", filter_str)
    if m:
        return ("cluster", m.group(1))
    m = re.fullmatch(r"node:(.+)", filter_str)
    if m:
        if not _IP_PATTERN.match(m.group(1)):
            raise ValueError(FILTER_USAGE_HINT)
        return ("node", m.group(1))
    raise ValueError(FILTER_USAGE_HINT)


def _ip_where(ips: list[str] | None) -> str:
    """ip 集合过滤片段（与 params['ips'] 配对使用）。

    None = 不过滤（无 filter 参数的既有行为）；[] = 过滤到空（unmanaged 差集为空
    的诚实语义——绝不能把空集当「不过滤」静默放大成全站视角）。
    """
    return " AND Attributes['ip'] IN %(ips)s" if ips is not None else ""


def _is_counter(metric_name: str) -> tuple[bool, str]:
    """Check if a metric is a cumulative counter and return its source table.

    Returns (is_counter, source_table) where source_table is
    'otel_metrics_sum' or 'otel_metrics_gauge'.

    Detection order:
    1. Check otel_metrics_sum for monotonic cumulative sum (definitive OTel counter)
    2. Prometheus _total suffix heuristic (for gauge-stored counters)
    """
    # Check 1: OTel Sum table — monotonic cumulative = definitive counter
    rows = execute_query(
        "SELECT 1 FROM otel_metrics_sum "
        "WHERE MetricName = %(name)s AND IsMonotonic = 1 AND AggregationTemporality = 2 LIMIT 1",
        {"name": metric_name},
    )
    if rows:
        return True, "otel_metrics_sum"
    # Check 2: Prometheus convention — metric ends with _total
    if metric_name.endswith("_total"):
        return True, "otel_metrics_gauge"
    return False, "otel_metrics_gauge"


# ── Public API ─────────────────────────────────────────────────────────


def query_metric_names() -> list[str]:
    if _use_legacy_schema():
        from app.services import metrics_legacy
        return metrics_legacy.query_metric_names()
    rows = execute_query(
        "SELECT DISTINCT MetricName FROM otel_metrics_gauge "
        "UNION DISTINCT "
        "SELECT DISTINCT MetricName FROM otel_metrics_sum "
        "ORDER BY MetricName"
    )
    if rows is None:
        return []
    return [r[0] for r in rows]


def query_avg_latency_series(
    metric_name: str,
    since: str = "1h",
    interval: str = "5m",
    latency_type: str = "request",
    ips: list[str] | None = None,
) -> list[dict[str, Any]]:
    """平均请求处理耗时时间序列（metrics-avg-latency-card，design D1/D2）。

    histogram 专用：每桶窗口增量比值 ΣΔSum / ΣΔCount（ms）。
    - lagInFrame 默认取自身 → 首桶增量为 0（与 QPS 卡 counter 差分一致）
    - 负增量（计数器重启）钳 0；c_inc=0 的桶 avg=0.0（无请求被处理的事实语义）
    - ips：集群筛选 ip 集合（None=不过滤）

    返回 ``{"points": [...], "window_avg_ms": float | None}``——window_avg_ms 为
    全窗口聚合均值（design D13，头部口径），ΣΔCount=0 时为 None。
    """
    if _use_legacy_schema():
        from app.services import metrics_legacy
        return metrics_legacy.query_avg_latency_series(
            metric_name, since=since, interval=interval, latency_type=latency_type, ips=ips
        )
    since_sec = _parse_since_seconds(since)
    interval_sec = _parse_interval_seconds(interval)
    ip_where = _ip_where(ips)
    params: dict[str, Any] = {"name": metric_name, "since": since_sec}
    if ips is not None:
        params["ips"] = ips

    rows = execute_query(f"""
        SELECT
            bucket,
            greatest(sum(s_inc), 0) AS s_total,
            greatest(sum(c_inc), 0) AS c_total
        FROM (
            SELECT
                bucket,
                Attributes,
                s_last,
                c_last,
                greatest(s_last - lagInFrame(s_last, 1, s_last)
                         OVER (PARTITION BY Attributes ORDER BY bucket ASC), 0) AS s_inc,
                greatest(c_last - lagInFrame(c_last, 1, c_last)
                         OVER (PARTITION BY Attributes ORDER BY bucket ASC), 0) AS c_inc
            FROM (
                SELECT
                    toUnixTimestamp(toStartOfInterval(TimeUnix,
                                  INTERVAL {interval_sec} SECOND)) AS bucket,
                    Attributes,
                    argMax(Sum, TimeUnix) AS s_last,
                    argMax(Count, TimeUnix) AS c_last,
                    count(*) AS sample_count
                FROM otel_metrics_histogram
                WHERE MetricName = %(name)s
                  AND Attributes['type'] = %(latency_type)s
                  AND TimeUnix > now() - INTERVAL %(since)s SECOND
                  {ip_where}
                GROUP BY bucket, Attributes
            )
        )
        GROUP BY bucket
        ORDER BY bucket
    """, {**params, **{"latency_type": latency_type}})

    if rows is None:
        return {"points": [], "window_avg_ms": None}
    points = [
        {
            "metric_name": metric_name,
            "timestamp": r[0],
            "avg": round(r[1] / r[2], 3) if r[2] > 0 else 0.0,
            "sample_count": int(r[2]),
        }
        for r in rows
    ]
    # 头部窗口聚合口径（design D13）：ΣΔSum / ΣΔCount 全窗口单次舍入，与快速响应占比卡同约定
    total_s = sum(float(r[1]) for r in rows)
    total_c = sum(float(r[2]) for r in rows)
    window_avg_ms = round(total_s / total_c, 3) if total_c > 0 else None
    return {"points": points, "window_avg_ms": window_avg_ms}


# 快速响应占比的兜底阈值（ms）：取不到 ExplicitBounds 时使用（design D2）
DEFAULT_FAST_RATIO_THRESHOLD_MS = 10.0


def query_latency_bounds(
    metric_name: str,
    since: str = "1h",
    latency_type: str = "request",
    ips: list[str] | None = None,
) -> list[float]:
    """取窗口内最新的 histogram 桶边界（ExplicitBounds）。

    桶边界由 Edge 采集端定义（本仓库无控制点），故一律读数据、不硬编码
    （metrics-fast-ratio-card design D2）。无行时返回 []。
    """
    if _use_legacy_schema():
        from app.services import metrics_legacy
        return metrics_legacy.query_latency_bounds(
            metric_name, since=since, latency_type=latency_type, ips=ips
        )
    since_sec = _parse_since_seconds(since)
    ip_where = _ip_where(ips)
    params: dict[str, Any] = {"name": metric_name, "since": since_sec, "latency_type": latency_type}
    if ips is not None:
        params["ips"] = ips

    rows = execute_query(f"""
        SELECT ExplicitBounds
        FROM otel_metrics_histogram
        WHERE MetricName = %(name)s
          AND Attributes['type'] = %(latency_type)s
          AND TimeUnix > now() - INTERVAL %(since)s SECOND
          {ip_where}
        ORDER BY TimeUnix DESC
        LIMIT 1
    """, params)
    if not rows or not rows[0][0]:
        return []
    return [float(b) for b in rows[0][0]]


def _resolve_bound_index(bounds: list[float], threshold_ms: float | None) -> int:
    """把阈值解析为桶下标（1-based，供 `BucketCounts[i]` 使用）。

    阈值只能是桶边界上的值：桶是区间计数，桶内任意点（如 30ms）不可精确得知，
    故非边界值一律拒绝（端点转 400 中文），不插值、不吸附（design D1/D2）。
    """
    if not bounds:
        return 1
    if threshold_ms is None:
        return 1
    for i, b in enumerate(bounds, start=1):
        if abs(b - float(threshold_ms)) < 1e-6:
            return i
    legal = " / ".join(f"{b:g}" for b in bounds)
    raise ValueError(f"阈值须为采集桶边界之一（{legal} ms），桶内数值无法精确统计")


def _fast_bucket_prefix_expr(bound_index: int) -> str:
    """`BucketCounts` 前 N 桶求和表达式（N = 1-based 桶下标 = 阈值在 ExplicitBounds 中的位置）。

    **关键语义（2026-11-02 实测纠正）**：ClickHouse `otel_metrics_histogram.BucketCounts`
    是**逐桶非累计**计数——`BucketCounts[1]` = 落在 (‑∞, bounds[0]] 的请求数，
    `BucketCounts[2]` = 落在 (bounds[0], bounds[1]] 的请求数，依此类推。
    故「≤阈值(bounds[k-1])」= 前 k 个桶的**前缀和**（k 即 `_resolve_bound_index`
    返回的 1-based 边界下标），直接取 `BucketCounts[k]` 只会得到「该格自身」的数量——
    首边界之外全是极小值（实测 50ms 选项曾返回 0.01%，而真实应为 99.99%）。
    """
    n = max(1, int(bound_index))
    return f"arraySum(arraySlice(BucketCounts, 1, {n}))"


def query_fast_ratio_series(
    metric_name: str,
    since: str = "1h",
    interval: str = "5m",
    latency_type: str = "request",
    threshold_ms: float | None = None,
    ips: list[str] | None = None,
) -> dict[str, Any]:
    """快速响应占比时间序列（metrics-fast-ratio-card design D1-D4）。

    histogram 专用：每桶窗口增量**精确占比**
    `ΣΔBucketCounts[i] / ΣΔCount * 100`，i 为阈值所在桶边界下标（1-based）。
    - 零插值：桶边界处可精确计数，桶内分布不可知（P95/P99 插值在 10ms 首桶下是伪值）
    - ΔCount=0 的桶不出点（0% 会被误读为「全部请求都很慢」）
    - 阈值/边界随结果返回，前端下拉选项据此渲染（不硬编码）
    """
    if _use_legacy_schema():
        from app.services import metrics_legacy
        return metrics_legacy.query_fast_ratio_series(
            metric_name, since=since, interval=interval, latency_type=latency_type,
            threshold_ms=threshold_ms, ips=ips,
        )
    since_sec = _parse_since_seconds(since)
    interval_sec = _parse_interval_seconds(interval)
    ip_where = _ip_where(ips)
    bounds = query_latency_bounds(metric_name, since=since, latency_type=latency_type, ips=ips)
    bound_index = _resolve_bound_index(bounds, threshold_ms)
    threshold = bounds[bound_index - 1] if bounds else DEFAULT_FAST_RATIO_THRESHOLD_MS

    params: dict[str, Any] = {"name": metric_name, "since": since_sec, "latency_type": latency_type}
    if ips is not None:
        params["ips"] = ips

    rows = execute_query(f"""
        SELECT
            bucket,
            greatest(sum(f_inc), 0) AS f_total,
            greatest(sum(c_inc), 0) AS c_total
        FROM (
            SELECT
                bucket,
                Attributes,
                c_last,
                greatest(f_last - lagInFrame(f_last, 1, f_last)
                         OVER (PARTITION BY Attributes ORDER BY bucket ASC), 0) AS f_inc,
                greatest(c_last - lagInFrame(c_last, 1, c_last)
                         OVER (PARTITION BY Attributes ORDER BY bucket ASC), 0) AS c_inc
            FROM (
                SELECT
                    toUnixTimestamp(toStartOfInterval(TimeUnix,
                                  INTERVAL {interval_sec} SECOND)) AS bucket,
                    Attributes,
                    argMax({_fast_bucket_prefix_expr(bound_index)}, TimeUnix) AS f_last,
                    argMax(Count, TimeUnix) AS c_last,
                    count(*) AS sample_count
                FROM otel_metrics_histogram
                WHERE MetricName = %(name)s
                  AND Attributes['type'] = %(latency_type)s
                  AND TimeUnix > now() - INTERVAL %(since)s SECOND
                  {ip_where}
                GROUP BY bucket, Attributes
            )
        )
        GROUP BY bucket
        ORDER BY bucket
    """, params)

    points: list[dict[str, Any]] = []
    total_fast = 0.0
    total_count = 0
    for r in rows or []:
        c_total = int(r[2])
        if c_total <= 0:
            continue  # design D3：无请求桶不出点
        total_fast += float(r[1])
        total_count += c_total
        points.append({
            "metric_name": metric_name,
            "timestamp": r[0],
            "avg": round(float(r[1]) / c_total * 100, 2),
            "sample_count": c_total,
        })
    # 头部窗口聚合口径（design D13）：ΣΔ前 k 桶 / ΣΔCount，全窗口单次舍入，
    # 与 bucket_stats 同源（阈值=首边界时严格等于首枚 chip 值）
    window_ratio = round(total_fast / total_count * 100, 2) if total_count > 0 else None
    return {"points": points, "threshold_ms": threshold, "bounds": bounds, "window_ratio": window_ratio}


def query_fast_ratio_bucket_stats(
    metric_name: str,
    since: str = "1h",
    interval: str = "5m",
    latency_type: str = "request",
    ips: list[str] | None = None,
    bounds: list[float] | None = None,
) -> dict[str, Any] | None:
    """各桶区间自身的精确占比与计数（metrics-fast-ratio-card design D9，2026-11-03 扩展）。

    窗口聚合（非时间序列）：`counts[i] = ΣΔBucketCounts[i]`（lagInFrame 逐元素差分、
    负增量钳 0、跨序列跨时段求和），`ratios[i] = counts[i] / ΣΔCount × 100`（两位小数）。
    差分语义与 query_fast_ratio_series 完全同构（重置安全、多序列分区继承）；含溢出桶
    `(bounds[-1], +∞)`，数组长度 = len(bounds) + 1。分布与阈值无关——阈值只影响
    series 的累计前缀，阈值切换重发属幂等冗余。

    - 窗口总请求 `ΣΔCount ≤ 0` → 返回 None（不显示全 0 分布，D3 同语义）
    - 取不到桶边界 → 返回 None（无法给桶贴标签）
    - `bounds` 由调用方复用 series 查询结果传入，避免重复发边界查询
    """
    if _use_legacy_schema():
        from app.services import metrics_legacy
        return metrics_legacy.query_fast_ratio_bucket_stats(
            metric_name, since=since, interval=interval, latency_type=latency_type, ips=ips, bounds=bounds
        )
    if bounds is None:
        bounds = query_latency_bounds(metric_name, since=since, latency_type=latency_type, ips=ips)
    if not bounds:
        return None
    since_sec = _parse_since_seconds(since)
    interval_sec = _parse_interval_seconds(interval)
    ip_where = _ip_where(ips)
    params: dict[str, Any] = {"name": metric_name, "since": since_sec, "latency_type": latency_type}
    if ips is not None:
        params["ips"] = ips

    rows = execute_query(f"""
        SELECT
            f_deltas,
            c_inc
        FROM (
            SELECT
                bucket,
                Attributes,
                c_last,
                arrayMap((f, p) -> greatest(f - p, 0),
                         arraySlice(f_arr, 1, least(length(f_arr), length(f_prev))),
                         arraySlice(f_prev, 1, least(length(f_arr), length(f_prev)))) AS f_deltas,
                greatest(c_last - c_prev, 0) AS c_inc
            FROM (
                SELECT
                    bucket,
                    Attributes,
                    f_arr,
                    c_last,
                    lagInFrame(f_arr, 1, f_arr)
                        OVER (PARTITION BY Attributes ORDER BY bucket ASC) AS f_prev,
                    lagInFrame(c_last, 1, c_last)
                        OVER (PARTITION BY Attributes ORDER BY bucket ASC) AS c_prev
                FROM (
                    SELECT
                        toUnixTimestamp(toStartOfInterval(TimeUnix,
                                      INTERVAL {interval_sec} SECOND)) AS bucket,
                        Attributes,
                        argMax(BucketCounts, TimeUnix) AS f_arr,
                        argMax(Count, TimeUnix) AS c_last
                    FROM otel_metrics_histogram
                    WHERE MetricName = %(name)s
                      AND Attributes['type'] = %(latency_type)s
                      AND TimeUnix > now() - INTERVAL %(since)s SECOND
                      {ip_where}
                    GROUP BY bucket, Attributes
                )
            )
        )
    """, params)

    # SQL 已按元素钳 0；此处仅跨序列/跨时段按元素位置求和（长度不齐短行补 0）
    bucket_sums: list[float] = []
    total = 0
    for f_deltas, c_inc in rows or []:
        total += max(int(c_inc or 0), 0)
        for i, d in enumerate(f_deltas or []):
            if d is None:
                continue
            if i >= len(bucket_sums):
                bucket_sums.extend([0.0] * (i + 1 - len(bucket_sums)))
            bucket_sums[i] += float(d)
    if total <= 0:
        return None
    ratios = [round(s / total * 100, 2) for s in bucket_sums]
    counts = [int(s) for s in bucket_sums]
    return {"bounds": [float(b) for b in bounds], "ratios": ratios, "counts": counts, "total": total}


def query_time_series(
    metric_name: str,
    since: str = "1h",
    interval: str = "5m",
    label: str | None = None,
    ips: list[str] | None = None,
) -> list[dict[str, Any]]:
    if _use_legacy_schema():
        from app.services import metrics_legacy
        return metrics_legacy.query_time_series(
            metric_name, since=since, interval=interval, label=label, ips=ips
        )
    since_sec = _parse_since_seconds(since)
    interval_sec = _parse_interval_seconds(interval)
    is_counter_val, source_table = _is_counter(metric_name)

    # Build label filter
    label_where = ""
    params: dict[str, Any] = {"name": metric_name, "since": since_sec}
    if label and ":" in label:
        key, val = label.split(":", 1)
        # 键不过安全字符集时跳过该过滤条件（与本模块 _parse_since_seconds 的
        # 宽容降级风格一致），绝不把未校验的键拼进 SQL
        if _LABEL_KEY_PATTERN.match(key):
            label_where = f"AND Attributes['{key}'] = %(label_val)s"
            params["label_val"] = val
    ip_where = _ip_where(ips)
    if ips is not None:
        params["ips"] = ips

    if is_counter_val:
        # Counter path — calculate rate（相邻桶差分，Prometheus rate 的标准做法）
        # 不能用"桶内 max-min ÷ 桶宽"：当采集粒度 ≥ 桶粒度时（如 1/min 数据配 1m 桶）
        # 每桶只有 1 个样本，单点无增量 → 全线归零（2026-09-18 指标总览 QPS 全零事故）。
        # 改为：每桶取各序列末值求和，与上一桶末值做差、除以桶间实际间隔——
        # 单样本桶、稀疏桶、计数器复位（负差 → 钳 0）均正确。
        sql = f"""
            SELECT
                bucket,
                greatest((s_last - prev_last) / greatest(
                    date_diff('second', prev_t_last, t_last), 1), 0) AS rate_val,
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
                            toUnixTimestamp(toStartOfInterval(TimeUnix,
                                          INTERVAL {interval_sec} SECOND)) AS bucket,
                            Attributes,
                            argMax(Value, TimeUnix) AS v_last,
                            max(TimeUnix) AS t_last,
                            count(*) AS cnt
                        FROM {source_table}
                        WHERE MetricName = %(name)s
                          AND TimeUnix > now() - INTERVAL %(since)s SECOND
                          {label_where}
                          {ip_where}
                        GROUP BY bucket, Attributes
                    )
                    GROUP BY bucket
                    ORDER BY bucket
                )
            )
            ORDER BY bucket
        """
        rows = execute_query(sql, params)
        if rows is None:
            return []
        return [
            {
                "metric_name": metric_name,
                "timestamp": r[0],
                "avg": max(float(r[1]), 0.0) if r[1] is not None else 0.0,
                "sample_count": r[2],
                # 计数器路径的 avg 实为每秒速率：带单位供前端头部展示（0.017/s），
                # 避免"计数"类指标名 + 裸数字造成语义歧义
                "unit": "/s",
            }
            for r in rows
            if r[1] is not None
        ]

    # Gauge path — raw avg/max/min/last values（last=桶内最新读数，供卡片头部展示"当前值"）
    sql = f"""
        SELECT
            toUnixTimestamp(toStartOfInterval(TimeUnix,
                          INTERVAL {interval_sec} SECOND)) AS bucket,
            avg(Value) AS avg_val,
            max(Value) AS max_val,
            min(Value) AS min_val,
            argMax(Value, TimeUnix) AS last_val,
            count(*) AS sample_count
        FROM otel_metrics_gauge
        WHERE MetricName = %(name)s
          AND TimeUnix > now() - INTERVAL %(since)s SECOND
          {label_where}
          {ip_where}
        GROUP BY bucket
        ORDER BY bucket
    """
    rows = execute_query(sql, params)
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


# 业务口径：与指标总览图表保持一致的序列过滤（指标名 → (label键, label值)）
_GAUGE_LATEST_FILTERS: dict[str, tuple[str, str]] = {
    # 「Nginx 活跃连接数」仅统计 state=active，忽略 accepted/handled 等其他状态序列
    "edge_nginx_http_current_connections": ("state", "active"),
}


def query_summary(window_sec: int = 300) -> tuple[dict[str, float], bool]:
    """汇总卡片：gauge 取最新值，计数器取窗口内增量。

    - otel_metrics_sum 全部为累计计数器 → 窗口内增量 max(Value) - min(Value)
      （按指标聚合时，Σ(max_i - min_i) ≡ Σmax - Σmin，无需逐序列分组）
    - otel_metrics_gauge 为瞬时值 → 逐序列取最新后求和（多节点/多序列确定性汇总，
      单序列时等价于最新值）；但 _total 后缀实为计数器，同样按增量计算
      （与 _is_counter 的 Prometheus 后缀启发式一致）
    - _GAUGE_LATEST_FILTERS 中的指标按业务口径过滤序列
    - 返回 (汇总, source_ok)：任一底层查询执行成功（含空结果）即连接可用；
      全部失败（execute_query 返回 None）→ False，供指标页数据源横幅判断
    """
    if _use_legacy_schema():
        from app.services import metrics_legacy
        return metrics_legacy.query_summary(window_sec=window_sec)
    result: dict[str, float] = {}
    source_ok = False

    filter_clauses = " OR ".join(
        f"(MetricName != '{name}' OR Attributes['{key}'] = '{val}')"
        for name, (key, val) in _GAUGE_LATEST_FILTERS.items()
    )
    gauge_extra = f" AND ({filter_clauses})" if filter_clauses else ""

    gauge_rows = execute_query(f"""
        SELECT MetricName, sum(latest) AS latest_value
        FROM (
            SELECT MetricName, Attributes, argMax(Value, TimeUnix) AS latest
            FROM otel_metrics_gauge
            WHERE TimeUnix > now() - INTERVAL {window_sec} SECOND
              AND NOT endsWith(MetricName, '_total')
              {gauge_extra}
            GROUP BY MetricName, Attributes
        )
        GROUP BY MetricName
    """)
    if gauge_rows is not None:
        source_ok = True
        result.update({r[0]: float(r[1]) for r in gauge_rows})

    sum_rows = execute_query(f"""
        SELECT MetricName, greatest(max(Value) - min(Value), 0) AS window_inc
        FROM otel_metrics_sum
        WHERE TimeUnix > now() - INTERVAL {window_sec} SECOND
        GROUP BY MetricName
    """)
    if sum_rows is not None:
        source_ok = True
        result.update({r[0]: float(r[1]) for r in sum_rows})

    gauge_counter_rows = execute_query(f"""
        SELECT MetricName, greatest(max(Value) - min(Value), 0) AS window_inc
        FROM otel_metrics_gauge
        WHERE TimeUnix > now() - INTERVAL {window_sec} SECOND
          AND endsWith(MetricName, '_total')
        GROUP BY MetricName
    """)
    if gauge_counter_rows is not None:
        source_ok = True
        result.update({r[0]: float(r[1]) for r in gauge_counter_rows})

    return result, source_ok


def query_connection_states(window_sec: int = 300, ips: list[str] | None = None) -> dict[str, float]:
    """Nginx 连接状态细分。

    - active/reading/writing/waiting 为瞬时状态：逐序列取最新值后按状态求和
      （与 query_summary 的 gauge 口径一致）
    - accepted/handled 是自启动以来的累计计数器，不作为瞬时状态返回；
      仅返回 accepted 的窗口增量（近 window_sec 秒新建连接数），键为 accepted_delta
      （增量口径同 query_summary 计数器：max - min）
    - 无数据时返回空 dict
    """
    if _use_legacy_schema():
        from app.services import metrics_legacy
        return metrics_legacy.query_connection_states(window_sec=window_sec, ips=ips)
    result: dict[str, float] = {}
    ip_where = _ip_where(ips)
    params: dict[str, Any] = {"window": window_sec}
    if ips is not None:
        params["ips"] = ips

    rows = execute_query(f"""
        SELECT Attributes['state'] AS state, sum(latest) AS latest_value
        FROM (
            SELECT Attributes, argMax(Value, TimeUnix) AS latest
            FROM otel_metrics_gauge
            WHERE TimeUnix > now() - INTERVAL %(window)s SECOND
              AND MetricName = 'edge_nginx_http_current_connections'
              AND Attributes['state'] NOT IN ('accepted', 'handled')
              {ip_where}
            GROUP BY Attributes
        )
        GROUP BY state
    """, params)
    if rows:
        result.update({r[0]: float(r[1]) for r in rows if r[0]})

    delta_rows = execute_query(f"""
        SELECT greatest(max(Value) - min(Value), 0) AS window_inc
        FROM otel_metrics_gauge
        WHERE TimeUnix > now() - INTERVAL %(window)s SECOND
          AND MetricName = 'edge_nginx_http_current_connections'
          AND Attributes['state'] = 'accepted'
          {ip_where}
    """, params)
    if delta_rows:
        first = delta_rows[0]
        if first and first[0] is not None:
            result["accepted_delta"] = float(first[0])

    return result


def query_route_stats(
    stats_type: str = "qps",
    since: str = "24h",
    limit: int = 10,
    latency_type: str = "request",
    ips: list[str] | None = None,
) -> list[dict[str, Any]]:
    if _use_legacy_schema():
        from app.services import metrics_legacy
        return metrics_legacy.query_route_stats(
            stats_type=stats_type, since=since, limit=limit, latency_type=latency_type, ips=ips
        )
    since_sec = _parse_since_seconds(since)

    if stats_type == "qps":
        return _query_route_qps(since_sec, limit, ips)
    elif stats_type == "bandwidth":
        return _query_route_bandwidth(since_sec, limit, ips)
    elif stats_type == "error_rate":
        return _query_route_error_rate(since_sec, limit, ips)
    elif stats_type == "latency":
        return _query_route_latency(since_sec, limit, latency_type, ips)
    return []


def _query_route_qps(since_sec: int, limit: int, ips: list[str] | None = None) -> list[dict[str, Any]]:
    # 累计计数器：窗口内增量 = 每条序列的 max - min，再按路由汇总。
    # 注意：子查询按 code 拆分，外层必须 sum(total_inc)——直接引用别名会触发
    # CH Code 215（total_inc not under aggregate function），曾被吞成空结果
    # 导致路由统计页全空。
    rows = execute_query(f"""
        SELECT
            route_id,
            uri,
            greatest(sum(total_inc) / %(since)s, 0) AS requests_per_sec,
            greatest(sum(total_inc), 0) AS total_requests,
            sum(sample_count) AS sample_count
        FROM (
            SELECT
                Attributes['route'] AS route_id,
                Attributes['matched_uri'] AS uri,
                Attributes['code'] AS code,
                max(Value) - min(Value) AS total_inc,
                count(*) AS sample_count
            FROM otel_metrics_sum
            WHERE MetricName = 'edge_http_status'
              AND TimeUnix > now() - INTERVAL %(since)s SECOND
              {_ip_where(ips)}
            GROUP BY route_id, uri, code
        )
        GROUP BY route_id, uri
        ORDER BY requests_per_sec DESC
        LIMIT %(limit)s
    """, {**{"since": since_sec, "limit": limit}, **({"ips": ips} if ips is not None else {})})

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
    # 累计计数器：窗口内增量 = 每条序列的 max - min，再按路由/方向汇总
    # 外层 sum(total_inc)：同 _query_route_qps 的 Code 215 教训
    rows = execute_query(f"""
        SELECT
            route_id,
            uri,
            direction,
            greatest(sum(total_inc) / %(since)s, 0) AS bytes_per_sec,
            greatest(sum(total_inc), 0) AS total_bytes
        FROM (
            SELECT
                Attributes['route'] AS route_id,
                Attributes['matched_uri'] AS uri,
                Attributes['type'] AS direction,
                max(Value) - min(Value) AS total_inc
            FROM otel_metrics_sum
            WHERE MetricName = 'edge_bandwidth'
              AND TimeUnix > now() - INTERVAL %(since)s SECOND
              {_ip_where(ips)}
            GROUP BY route_id, uri, direction
        )
        GROUP BY route_id, uri, direction
        ORDER BY total_bytes DESC
        LIMIT %(limit)s
    """, {**{"since": since_sec, "limit": limit}, **({"ips": ips} if ips is not None else {})})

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
        for r in rows]


def _query_route_error_rate(since_sec: int, limit: int, ips: list[str] | None = None) -> list[dict[str, Any]]:
    # 累计计数器：窗口内增量 = 每条 (路由, code) 序列的 max - min
    rows = execute_query(f"""
        SELECT
            route_id,
            uri,
            sumIf(inc, code LIKE '4%%') AS client_errors,
            sumIf(inc, code LIKE '5%%') AS server_errors,
            sum(inc) AS total_requests,
            sum(sample_count) AS sample_count
        FROM (
            SELECT
                Attributes['route'] AS route_id,
                Attributes['matched_uri'] AS uri,
                Attributes['code'] AS code,
                max(Value) - min(Value) AS inc,
                count(*) AS sample_count
            FROM otel_metrics_sum
            WHERE MetricName = 'edge_http_status'
              AND TimeUnix > now() - INTERVAL %(since)s SECOND
              {_ip_where(ips)}
            GROUP BY route_id, uri, code
        )
        GROUP BY route_id, uri
        HAVING total_requests > 0
        ORDER BY client_errors + server_errors DESC
        LIMIT %(limit)s
    """, {**{"since": since_sec, "limit": limit}, **({"ips": ips} if ips is not None else {})})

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


def _query_route_latency(since_sec: int, limit: int, latency_type: str, ips: list[str] | None = None) -> list[dict[str, Any]]:
    rows = execute_query(f"""
        SELECT
            Attributes['route'] AS route_id,
            Attributes['matched_uri'] AS uri,
            Attributes['type'] AS latency_type,
            avg(Sum / Count) AS avg_latency_ms,
            max(Max) AS max_latency_ms,
            count(*) AS sample_count
        FROM otel_metrics_histogram
        WHERE MetricName = 'edge_http_latency'
          AND TimeUnix > now() - INTERVAL %(since)s SECOND
          AND Attributes['type'] = %(latency_type)s
          {_ip_where(ips)}
        GROUP BY route_id, uri, latency_type
        ORDER BY avg_latency_ms DESC
        LIMIT %(limit)s
    """, {**{"since": since_sec, "latency_type": latency_type, "limit": limit}, **({"ips": ips} if ips is not None else {})})

    if rows is None:
        return []
    return [
        {
            "route_id": r[0],
            "uri": r[1],
            "latency_type": r[2],
            "avg_latency_ms": float(r[3]),
            "max_latency_ms": float(r[4]),
            "sample_count": int(r[5]),
        }
        for r in rows
    ]


def query_status_analysis(since: str = "24h", ips: list[str] | None = None) -> list[dict[str, Any]]:
    if _use_legacy_schema():
        from app.services import metrics_legacy
        return metrics_legacy.query_status_analysis(since=since, ips=ips)
    since_sec = _parse_since_seconds(since)
    # 累计计数器：窗口内增量 = 每条 code 序列的 max - min，再按状态类汇总
    rows = execute_query(f"""
        SELECT
            status_class,
            sum(inc) AS request_count
        FROM (
            SELECT
                CASE
                    WHEN Attributes['code'] LIKE '2%%' THEN '2xx'
                    WHEN Attributes['code'] LIKE '3%%' THEN '3xx'
                    WHEN Attributes['code'] LIKE '4%%' THEN '4xx'
                    WHEN Attributes['code'] LIKE '5%%' THEN '5xx'
                    ELSE '其他'
                END AS status_class,
                Attributes['code'] AS code,
                max(Value) - min(Value) AS inc
            FROM otel_metrics_sum
            WHERE MetricName = 'edge_http_status'
              AND TimeUnix > now() - INTERVAL %(since)s SECOND
              {_ip_where(ips)}
            GROUP BY status_class, code
        )
        GROUP BY status_class
        HAVING request_count > 0
        ORDER BY request_count DESC
    """, {**{"since": since_sec}, **({"ips": ips} if ips is not None else {})})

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
    if _use_legacy_schema():
        from app.services import metrics_legacy
        return metrics_legacy.query_time_comparison(
            comparison_type=comparison_type, days=days, ips=ips
        )
    if comparison_type == "day_over_day":
        return _query_day_over_day(ips)
    elif comparison_type == "hourly_distribution":
        return _query_hourly_distribution(days, ips)
    elif comparison_type == "week_over_week":
        return _query_week_over_week(ips)
    return {}


def _query_day_over_day(ips: list[str] | None = None) -> dict[str, Any]:
    # 累计计数器：窗口内增量 = 每条序列的 max - min
    today_rows = execute_query(f"""
        SELECT sum(inc) AS request_count, sum(sample_count) AS sample_count
        FROM (
            SELECT
                Attributes['route'] AS route_id,
                Attributes['code'] AS code,
                max(Value) - min(Value) AS inc,
                count(*) AS sample_count
            FROM otel_metrics_sum
            WHERE MetricName = 'edge_http_status'
              AND TimeUnix > toStartOfDay(now())
              {_ip_where(ips)}
            GROUP BY route_id, code
        )
    """, {"ips": ips} if ips is not None else {})
    yesterday_rows = execute_query(f"""
        SELECT sum(inc) AS request_count, sum(sample_count) AS sample_count
        FROM (
            SELECT
                Attributes['route'] AS route_id,
                Attributes['code'] AS code,
                max(Value) - min(Value) AS inc,
                count(*) AS sample_count
            FROM otel_metrics_sum
            WHERE MetricName = 'edge_http_status'
              AND TimeUnix > toStartOfDay(now()) - INTERVAL 1 DAY
              AND TimeUnix <= toStartOfDay(now())
              {_ip_where(ips)}
            GROUP BY route_id, code
        )
    """, {"ips": ips} if ips is not None else {})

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
    rows = execute_query(f"""
        SELECT
            toHour(TimeUnix) AS hour_of_day,
            toDayOfWeek(TimeUnix) AS day_of_week,
            max(Value) - min(Value) AS request_count
        FROM otel_metrics_sum
        WHERE MetricName = 'edge_http_status'
          AND TimeUnix > now() - INTERVAL %(days)s DAY
          {_ip_where(ips)}
        GROUP BY hour_of_day, day_of_week
        ORDER BY day_of_week, hour_of_day
    """, {**{"days": days}, **({"ips": ips} if ips is not None else {})})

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
    # 累计计数器：窗口内增量 = 每条序列的 max - min
    this_week_rows = execute_query(f"""
        SELECT sum(inc) AS request_count, sum(sample_count) AS sample_count
        FROM (
            SELECT
                Attributes['route'] AS route_id,
                Attributes['code'] AS code,
                max(Value) - min(Value) AS inc,
                count(*) AS sample_count
            FROM otel_metrics_sum
            WHERE MetricName = 'edge_http_status'
              AND TimeUnix > toStartOfWeek(now())
              {_ip_where(ips)}
            GROUP BY route_id, code
        )
    """, {"ips": ips} if ips is not None else {})
    last_week_rows = execute_query(f"""
        SELECT sum(inc) AS request_count, sum(sample_count) AS sample_count
        FROM (
            SELECT
                Attributes['route'] AS route_id,
                Attributes['code'] AS code,
                max(Value) - min(Value) AS inc,
                count(*) AS sample_count
            FROM otel_metrics_sum
            WHERE MetricName = 'edge_http_status'
              AND TimeUnix > toStartOfWeek(now()) - INTERVAL 7 DAY
              AND TimeUnix <= toStartOfWeek(now())
              {_ip_where(ips)}
            GROUP BY route_id, code
        )
    """, {"ips": ips} if ips is not None else {})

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


def query_node_health(
    health_type: str = "status",
    status_filter: str | None = None,
    ips: list[str] | None = None,
) -> list[dict[str, Any]]:
    if _use_legacy_schema():
        from app.services import metrics_legacy
        return metrics_legacy.query_node_health(
            health_type=health_type, status_filter=status_filter, ips=ips
        )
    if health_type == "status":
        return _query_node_status(status_filter, ips)
    elif health_type == "resource":
        return _query_resource_usage(ips)
    return []


def _query_node_status(status_filter: str | None = None, ips: list[str] | None = None) -> list[dict[str, Any]]:
    rows = execute_query(f"""
        SELECT
            Attributes['ip'] AS node_ip,
            argMax(Value, TimeUnix) AS status,
            max(TimeUnix) AS last_seen,
            toUnixTimestamp(max(TimeUnix)) AS last_seen_ts
        FROM otel_metrics_gauge
        WHERE MetricName = 'up'
          {_ip_where(ips)}
        GROUP BY node_ip
        ORDER BY status ASC, last_seen DESC
    """, {"ips": ips} if ips is not None else {})

    if rows is None:
        return []

    result = [
        {
            "node_ip": r[0],
            "status": int(r[1]),
            "last_seen": str(r[2]),
            # epoch 秒：前端格式化的事实源（ClickHouse 服务器时区的字符串有歧义，不作展示依据）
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
    rows = execute_query(f"""
        SELECT
            Attributes['name'] AS dict_name,
            Attributes['ip'] AS node_ip,
            argMax(
                CASE WHEN MetricName = 'edge_shared_dict_capacity_bytes' THEN Value END,
                TimeUnix
            ) AS capacity_bytes,
            argMax(
                CASE WHEN MetricName = 'edge_shared_dict_free_space_bytes' THEN Value END,
                TimeUnix
            ) AS free_bytes
        FROM otel_metrics_gauge
        WHERE MetricName IN ('edge_shared_dict_capacity_bytes', 'edge_shared_dict_free_space_bytes')
          {_ip_where(ips)}
        GROUP BY dict_name, node_ip
    """, {"ips": ips} if ips is not None else {})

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
