# Proposal

## Why

2026-12-18 实测：ClickHouse exporter 回退为 `metrics_samples` + `metrics_indexes`（`metrics_*` 旧表结构，库 `esapm`），而平台全部指标 SQL 仍查 `otel_metrics_gauge / otel_metrics_sum / otel_metrics_histogram`，导致「连接测试成功」但指标查询报 `Code 60 Unknown table`、指标总览显示「无法连接」。用户裁决支持两套 schema 共存（按激活连接自动识别），直方图类卡先占位；「测试连接校验表结构 + 错误文案区分」单独拆变更。

## What Changes

- 新增激活连接 schema 自动探测（`system.tables`）：`otel` / `metrics` / `unknown`；同库两套都有时选 `metrics`；每连接配置变更（`invalidate()`）失效重探；`metrics_*` 存在 Distributed 表且集群分片 > 1 时用 distributed 表，否则本地表。
- 新增 `metrics_legacy.py` 查询实现（参考历史提交 `9faeb968` 的 `samples_v2/time_series_v2` 查询）：`metrics_samples` + 去重后的 `metrics_indexes`（`argMax(labels,timestamp_ms) GROUP BY metric_name,fingerprint`，避免 ReplacingMergeTree 重复行翻倍）、`JSONExtractString(labels,key)`、`timestamp_ms` 毫秒时间转换、`fingerprint` 逐序列分组；`ip` 标签用 `service_instance_id` 的 host 部分兜底；counter 判定链 temporality → `__temporality__` 标签 → `_total` 后缀 → 已知名单（`edge_bandwidth`、`edge_http_status`）。
- 直方图类端点（avg-latency / fast-ratio / 路由延迟）在 `metrics_*` 模式下返回空且不报错；`/metrics/summary` 增加 `data_schema` 与 `capabilities.histogram`。
- 前端：直方图能力为 false 时平均耗时/快速响应占比卡、耗时区间分布条、路由统计延迟视图显示「当前数据源不支持直方图指标」占位；其余页面照常。
- 不在本变更：ClickHouse 配置页测试连接校验表结构、错误文案区分（单独变更）。

## Capabilities

### New Capabilities

- `metrics-dual-schema`: 激活连接指标 schema 自动探测、`metrics_*` 旧表查询翻译、能力元信息与直方图占位。

### Modified Capabilities

- `clickhouse-metrics-query`: 指标名称、时序、summary 需求改为 schema 感知（OTel 原路径不变）。
