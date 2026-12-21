# metrics-dual-schema Specification

## Purpose
TBD - created by archiving change metrics-dual-schema. Update Purpose after archive.

## Requirements

### Requirement: 激活连接指标 schema 自动探测

系统 SHALL 在当前激活 ClickHouse 连接的数据库内自动探测指标表 schema：存在 `otel_metrics_gauge` 与 `otel_metrics_sum` 判定为 `otel`；存在 `metrics_samples` 与 `metrics_indexes` 判定为 `metrics`；同库两套同时存在时 SHALL 优先 `metrics`；皆无判定为 `unknown`。探测结果 SHALL 缓存并在 ClickHouse 配置失效（`clickhouse_client.invalidate()`，含切换激活连接）后重新探测。`metrics` 模式下若存在 `metrics_samples_distributed` 与 `metrics_indexes_distributed` 且集群分片数 > 1，查询 SHALL 使用 distributed 表，否则使用本地表。

#### Scenario: 仅 OTel 表
- **WHEN** 激活数据库存在 otel_metrics_gauge 与 otel_metrics_sum
- **THEN** schema SHALL 判定为 `otel`，查询走现有 OTel SQL（行为不变）

#### Scenario: 仅 metrics_* 表
- **WHEN** 激活数据库存在 metrics_samples 与 metrics_indexes 且无 OTel 指标表
- **THEN** schema SHALL 判定为 `metrics`，查询走 metrics_* 翻译 SQL

#### Scenario: 双套表共存
- **WHEN** 激活数据库同时存在两套指标表
- **THEN** schema SHALL 选择 `metrics`（当前 exporter 写入的新表）

#### Scenario: 切换激活连接重探
- **WHEN** 用户在 ClickHouse 配置页切换激活连接到另一套 schema 的连接
- **THEN** 后续指标查询 SHALL 按新连接的 schema 探测并使用对应查询路径，无需重启

#### Scenario: 多分片使用 distributed 表
- **WHEN** metrics 模式数据库存在 metrics_samples_distributed / metrics_indexes_distributed 且 system.clusters 分片数 > 1
- **THEN** 查询 SHALL 使用 *_distributed 表；分片数 = 1 时 SHALL 使用本地表

### Requirement: metrics_* 旧表查询翻译

`metrics` schema 下全部标量指标查询 SHALL 从 `metrics_samples`（别名 s）左连接去重后的 `metrics_indexes`（`SELECT metric_name, fingerprint, argMax(labels, timestamp_ms) AS labels, argMax(temporality, timestamp_ms) AS temporality FROM metrics_indexes GROUP BY metric_name, fingerprint`，别名 i）实现：时间过滤与分桶使用 `timestamp_ms`（毫秒），标签访问经 `JSONExtractString(i.labels,'key')`，逐序列分组键为 `fingerprint`；`ip` 标签取值 SHALL 优先 `labels.ip`，为空时取 `labels.service_instance_id` 冒号前的 host 部分。couter 判定 SHALL 按 `temporality='Cumulative'` → `labels.__temporality__='Cumulative'` → 指标名 `_total` 后缀 → 已知 counter 名单（至少含 `edge_bandwidth`、`edge_http_status`）顺序判定。

#### Scenario: 去重防止重复行翻倍
- **WHEN** metrics_indexes 中同一 (metric_name, fingerprint) 因 ReplacingMergeTree 未合并存在多行
- **THEN** JOIN 前 SHALL 按 (metric_name, fingerprint) 聚合去重，指标值不得重复计数

#### Scenario: gauge 与 counter 汇总口径
- **WHEN** 执行 summary / connection-states 查询
- **THEN** gauge 指标 SHALL 取窗口内逐 fingerprint 最新值后按 metric 求和（`edge_nginx_http_current_connections` 仅取 `state='active'` 且 accepted 返回窗口增量）
- **AND** counter 指标 SHALL 按逐 fingerprint 的 max-min 窗口增量求和

#### Scenario: ip 标签兜底
- **WHEN** 行标签含 `service_instance_id="10.1.1.5:16620"` 且无 `ip` 标签
- **THEN** 该行的 ip 值 SHALL 为 `10.1.1.5`，集群/节点筛选与节点健康按该值匹配

#### Scenario: 节点健康与资源查询
- **WHEN** 查询节点健康（status/resource）或 unmanaged 近期上报 ip
- **THEN** SHALL 使用 metrics_* 翻译查询并保持与 OTel 模式相同的返回字段（含 `last_seen_ts`）

#### Scenario: 反向排除的直方图指标
- **WHEN** metrics_* 模式下请求 avg-latency / fast-ratio（或路由统计 latency）
- **THEN** API SHALL 返回既有空响应形态且不抛错（不伪造直方图数据）

### Requirement: 指标能力元信息与直方图占位

`GET /api/v1/metrics/summary` 响应 SHALL 追加 `data_schema`（`otel`/`metrics`/`unknown`）与 `capabilities: {histogram: bool}`；`unknown` 时 `histogram` SHALL 为 true（由既有数据源横幅承担不可用提示，不误报能力缺失）。`capabilities.histogram === false` 时：指标总览页的平均耗时卡、快速响应占比卡、耗时区间分布条及路由统计的延迟视图 SHALL 显示「当前数据源不支持直方图指标」占位（不得显示为 0、空数据文案或报错）；其余卡片与查询页 SHALL 维持既有行为。

#### Scenario: metrics_* 数据源直方图占位
- **WHEN** summary 返回 capabilities.histogram=false
- **THEN** 指标总览页平均耗时卡与快速响应占比卡 SHALL 显示不支持占位文案，不显示阈值下拉与 0 值
- **AND** 耗时区间分布条 SHALL 不渲染
- **AND** 路由统计切换到延迟视图时 SHALL 显示不支持占位且不发延迟查询请求

#### Scenario: OTel 数据源行为不变
- **WHEN** summary 返回 capabilities.histogram=true
- **THEN** 各直方图卡、分布条与延迟视图 SHALL 按既有口径正常渲染
