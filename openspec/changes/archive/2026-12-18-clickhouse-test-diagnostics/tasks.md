# Tasks

## 1. TDD 红灯

- [x] 1.1 后端：测试连接 schema 校验（otel/metrics 识别、缺表失败、既有假客户端契约更新）
- [x] 1.2 后端：clickhouse_client 错误留痕 + summary `source_error/source_error_kind`
- [x] 1.3 前端：Banner 查询失败文案 + api/store 字段 + 配置页 schema 提示

## 2. 后端实现

- [x] 2.1 `metrics_schema` 暴露 `classify_tables`；`clickhouse_config._try_connect` 表结构校验
- [x] 2.2 `clickhouse_client` 线程局部错误类别（connect/query）+ `get_last_error*`
- [x] 2.3 `api/v1/metrics.py` summary 诊断字段

## 3. 前端实现

- [x] 3.1 `api/metrics.ts` + `stores/metricsDashboard.ts` / `stores/metrics.ts` + 两页传参
- [x] 3.2 `MetricsSourceBanner.vue` 双文案
- [x] 3.3 `ClickHouseConfig.vue` 成功提示识别 schema；`api/clickhouse.ts` 类型

## 4. 验证

- [x] 4.1 新增/受影响后端测试全绿；相关域回归
- [x] 4.2 前端相关 vitest + `vue-tsc -b` + eslint
- [x] 4.3 真机验证（测试连接 + 指标页横幅/查询错误）
- [x] 4.4 `openspec validate --all`

## 5. 验证记录（2026-12-18）

- 新增 `backend/tests/test_clickhouse_test_diagnostics.py`：12 passed（schema 校验/错误留痕/summary 诊断字段）
- 既有 clickhouse/metrics 域测试：116 passed；`-k "metric or clickhouse"` 全量绿
- 前端相关 6 文件：104 passed；`vue-tsc -b` 0 error；改动文件 eslint 仅既有 warning
- 真机：`POST /clickhouse/connections/test`（esapm）→ `{ok: true, detected_schema: "metrics"}`；default 库（无指标表）→ `ok: false, detected_schema: "unknown"` + 缺表诊断；`/metrics/summary` 返回 `source_error: null, source_error_kind: null, data_schema: "metrics"`
- `openspec validate --all`：242 passed / 0 failed
