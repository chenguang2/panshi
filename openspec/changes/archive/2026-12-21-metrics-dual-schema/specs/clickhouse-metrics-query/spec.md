# clickhouse-metrics-query Delta

## MODIFIED Requirements

### Requirement: List all metric names

The API SHALL provide an endpoint `GET /api/v1/metrics/names` that returns all distinct metric names from the active ClickHouse data source: in OTel schema from both `otel_metrics_gauge` and `otel_metrics_sum` (UNION)；在 `metrics_*` 旧表 schema 下从 `metrics_samples` 取 `DISTINCT metric_name`（schema 由激活连接自动探测，详见 `metrics-dual-schema`）。

#### Scenario: Get metric names
- **WHEN** a GET request is sent to `/api/v1/metrics/names`
- **THEN** the response SHALL contain a JSON array of metric names (strings)
- **AND** each name SHALL be a unique MetricName from the combined set of otel_metrics_gauge and otel_metrics_sum（OTel 模式）或 metrics_samples 的 metric_name（metrics_* 模式）

### Requirement: Query time-series data

The API SHALL provide an endpoint `GET /api/v1/metrics/{metric_name}` for querying time-series data with the following query parameters:

| Parameter | Type | Default | Description |
|---|---|---|---|
| `since` | string | `1h` | Time range: `1h`, `6h`, `24h`, `7d`, or ISO datetime |
| `interval` | string | `5m` | Aggregation interval: `1m`, `5m`, `15m`, `1h` |
| `label` | string | (optional) | Label filter in `key:value` format, e.g. `state:active`. Uses `Attributes['key'] = 'value'` for precise matching (Map syntax)（`metrics_*` 模式用 `JSONExtractString(labels,'key')`）. |

The response SHALL contain an array of buckets with `timestamp`, `avg`, `max`, `min`, `sample_count` fields.

OTel 模式下数据源 SHALL be `otel_metrics_gauge` for Gauge metrics、`otel_metrics_sum` for Sum/Counter metrics。`metrics_*` 模式下数据源 SHALL be `metrics_samples` 与去重后的 `metrics_indexes`（`argMax(labels, timestamp_ms) GROUP BY metric_name, fingerprint`），时间字段为 `timestamp_ms`（毫秒），逐序列分组键为 `fingerprint`，标签经 `JSONExtractString(labels,'key')` 读取。The `label` filter's key SHALL be validated against a server-side whitelist of allowed label keys; keys outside the whitelist SHALL be rejected (400) instead of being interpolated into ClickHouse SQL.

#### Scenario: Query with default parameters
- **WHEN** a GET request is sent to `/api/v1/metrics/edge_http_requests_total`
- **THEN** the response SHALL contain time buckets at 5-minute intervals for the last 1 hour
- **AND** counter metrics SHALL return rate values (not raw cumulative values)

#### Scenario: Query with time range
- **WHEN** a GET request is sent to `/api/v1/metrics/edge_nginx_http_current_connections?since=6h&interval=15m`
- **THEN** the response SHALL contain time buckets at 15-minute intervals for the last 6 hours

#### Scenario: Query with label filter
- **WHEN** a GET request is sent to `/api/v1/metrics/edge_nginx_http_current_connections?label=state:active`
- **THEN** the response SHALL only include data points where the `state` label equals `active`
- **AND** the filter SHALL use the `Attributes` Map syntax: `Attributes['state'] = 'active'`（OTel 模式）或 `JSONExtractString(labels,'state')`（`metrics_*` 模式）

#### Scenario: Label key whitelist

- **WHEN** a query carries a `label` filter whose key is not in the server-side whitelist of allowed label keys
- **THEN** the API SHALL reject the request with 400 instead of interpolating the key into ClickHouse SQL

#### Scenario: Counter auto-detection
- **WHEN** a query is executed
- **THEN** the backend SHALL determine if the metric is a Counter by checking `otel_metrics_sum` for `IsMonotonic = 1 AND AggregationTemporality = 2`（OTel 模式）；`metrics_*` 模式下按 temporality='Cumulative' → labels `__temporality__`='Cumulative' → `_total` 后缀 → 已知 counter 名单顺序判定
- **AND** SHALL fall back to Prometheus convention (metric name ends with `_total`) for Counter detection in `otel_metrics_gauge`
- **AND** SHALL calculate rate for Counter metrics: `rate = (max(Value) - min(Value)) / time_delta_seconds`
- **AND** SHALL return raw values for Gauge metrics

#### Scenario: Counter rate calculation
- **WHEN** querying `edge_http_requests_total` (a Counter-type metric stored in the gauge table)
- **THEN** the response SHALL contain rate values (not raw cumulative values)
- **AND** negative rate values SHALL be clamped to 0

#### Scenario: Counter single sample point
- **WHEN** querying a Counter metric and a bucket contains only one data point
- **THEN** the rate value for that bucket SHALL be 0
- **AND** the `sample_count` field SHALL be 1

### Requirement: Metrics summary endpoint

The API SHALL provide an endpoint `GET /api/v1/metrics/summary` that returns the latest value for each metric.

The summary SHALL aggregate by MetricName only (not by label combination), returning the latest sampled value per metric：OTel 模式 querying both `otel_metrics_gauge` and `otel_metrics_sum` via UNION ALL；`metrics_*` 模式从 `metrics_samples` + 去重 `metrics_indexes` 计算（gauge 取逐序列最新值求和、counter 取逐序列窗口增量求和）。

#### Scenario: Get latest values (aggregated by metric)
- **WHEN** a GET request is sent to `/api/v1/metrics/summary`
- **THEN** the response SHALL contain an object mapping each metric_name to its most recent sampled value
- **AND** metrics with multiple label dimensions (e.g. `edge_nginx_http_current_connections` with states) SHALL be aggregated into one entry per metric_name
