# Proposal

## Why

2026-12-18 事故：ClickHouse 配置页「测试连接」只执行 `SELECT 1`，连接到 `esapm` 库后报成功，但该库无平台要查的指标表（当时是 `metrics_*` 旧表，平台还在查 `otel_metrics_*`），指标总览把「查询失败（表不存在）」显示为「无法连接 ClickHouse」。用户要求单独拆出本变更：① 测试连接校验指标表结构并给出可行动诊断；② 指标数据源错误文案区分「连接不可用」与「查询失败（表/库/权限等）」。

## What Changes

- `clickhouse_config._try_connect`：`SELECT 1` 后读取 `system.tables` 并复用 `metrics_schema` 归类逻辑（`otel`/`metrics`/`unknown`）：
  - 识别到 otel 或 metrics 表 → `ok: true`，返回 `detected_schema`；
  - 连接成功但未识别到指标表 → `ok: false`，`error` 中文说明缺哪些表（列出现有库表摘要于 `error_detail`），`detected_schema: "unknown"`，按既有规则写入 `last_test_*`；
  - 失败响应保持 `{ok, error, error_detail}` 形态并始终附带 `detected_schema`。
- `clickhouse_client`：记录最近一次查询失败的线程局部错误与类别（`connect` / `query`），提供 `get_last_error()` / `get_last_error_kind()`。
- `/api/v1/metrics/summary`：`source_ok=false` 时追加 `source_error`（截断原文）与 `source_error_kind`（`connect`|`query`）；`source_ok=true` 时为 null。
- 前端：
  - ClickHouse 配置页测试成功提示带识别到的 schema 文案（`OTel 指标表` / `metrics_* 旧表`）；
  - `MetricsSourceBanner` 区分：连接不可用沿用原文案；查询失败显示「指标查询失败：{source_error}（{target}），请检查指标表结构或数据库配置」；
  - 两个指标 store 透传 `sourceError` / `sourceErrorKind`；`api/metrics.ts` 映射新字段。
- 不在本变更：指标双 schema 查询支持（已完成变更 `metrics-dual-schema`）。

## Capabilities

### New Capabilities

### Modified Capabilities

- `clickhouse-config-management`: 连接测试校验指标表结构并返回 `detected_schema` / 缺表诊断。
- `metrics-source-status`: summary 暴露 `source_error/source_error_kind`，横幅按连接不可用 vs 查询失败分别文案。
