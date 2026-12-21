# Tasks

## 1. TDD 红灯

- [x] 1.1 `backend/tests/test_metrics_legacy_schema.py`：schema 探测（otel/metrics/双套优先 metrics/unknown/单分片 vs 多分片 distributed）、legacy 各查询 SQL 形态与返回映射、能力元信息
- [x] 1.2 前端测试：store 能力位、总览占位、路由延迟占位

## 2. 后端实现

- [x] 2.1 `metrics_schema.py`：MetricsSchema + 探测/缓存/纯归类函数
- [x] 2.2 `metrics_legacy.py`：metrics_samples/metrics_indexes 查询实现（名称/时序/summary/连接状态/路由标量/状态分析/时间对比/节点健康/unmanaged/recent_ips）
- [x] 2.3 `metrics_service.py`：dispatcher + 直方图能力空结果
- [x] 2.4 `api/v1/metrics.py`：unmanaged 走 dispatcher；summary 返回 `data_schema` / `capabilities`

## 3. 前端实现

- [x] 3.1 `api/metrics.ts` + stores 接收能力位
- [x] 3.2 `MetricChartCard.vue` 支持不支持占位；`MetricsDashboard.vue` 直方图卡/分布条占位；`RouteStatsCard.vue` 延迟占位

## 4. 验证

- [x] 4.1 新增测试全绿；现有 metrics/clickhouse 域测试零回归
- [x] 4.2 前端相关 vitest + `vue-tsc -b`
- [x] 4.3 真机验证：`192.168.61.22/esapm`（metrics 模式）；OTel 模式由既有测试回归（本机未连 OTel CK）
- [x] 4.4 `openspec validate --all`、必要守卫测试

## 5. 验证记录（2026-12-18）

- 新增后端 `tests/test_metrics_legacy_schema.py`：33 passed
- 既有 metrics/clickhouse 域测试：139 passed
- 全量后端两遍：第一遍 2605 passed / 1 既有偶发失败（`test_global_rule_publish_status` 隔离复跑绿），第二遍（xdist_group）840 passed
- 前端相关 8 文件 126 passed；全量 vitest 3944 passed / 1 既有未关失败（`l3Closing.source.test.ts`：`docs/refactoring/sidebar-ia-audit-2026-12-08.md` 已被前序提交移入 `old/`，与本变更无关）
- `vue-tsc -b` 0 error；改动文件 eslint 0
- 真机（192.168.61.22/esapm，metrics schema）：`/metrics/summary` 返回 `source_ok=true, data_schema=metrics, capabilities.histogram=false`；浏览器实测平均耗时/占比卡出现「当前数据源不支持直方图指标」占位、分布条不渲染、路由统计延迟视图出现不支持占位、数据源横幅不出现
- `openspec validate --all`：241 passed / 0 failed
