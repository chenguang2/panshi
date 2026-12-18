# 指标双 schema 支持方案：`otel_metrics_*` + `metrics_*`（ESAPM 旧表）

> 日期：2026-12-18 ｜ 状态：提案（未动代码，待裁决）
> 基线：`before-esapm` tag（commit `711b05c4`）
> 相关：`docs/monitor/clickhouse-metrics-sql.md`、`backend/app/services/metrics_service.py`（1129 行）、`backend/app/api/v1/metrics.py`

## 1. 背景与已核实事实

- 目前激活连接指向 `192.168.61.22:9000 / 库 esapm`（`clickhouse.yaml`），连接测试成功但指标总览横幅报「无法连接 ClickHouse」。
- 真实原因：`metrics_service.py` 全部 SQL 查 `otel_metrics_gauge / otel_metrics_sum / otel_metrics_histogram`，该库没有这三张表；`app.log` 实测 `Code: 60 Unknown table expression identifier 'otel_metrics_sum'`。
- 该库实际表：`metrics_samples`、`metrics_indexes`（另有 `*_distributed`、视图 `v_metrics_distributed`）、日志/链路表。ClickHouse 版本 `26.8.2.1`。
- 历史上（`9faeb968`，2026-07 前）指标查询用的就是结构同源的 `esapm_metrics.samples_v2` + `time_series_v2`；`b5bf6b16` 迁移到 OTel 三表并重写全部 SQL。可参考旧实现（标签 JSON + fingerprint JOIN + `timestamp_ms` + `temporality` 判定）。

### 1.1 两套 schema 对照

| 维度 | OTel（现行） | metrics_*（实际库） |
|---|---|---|
| 表 | `otel_metrics_gauge` / `otel_metrics_sum` / `otel_metrics_histogram` | `metrics_samples`（样本）+ `metrics_indexes`（标签/时序类型） |
| 组织 | 宽表，行 = 指标值 + 属性 + 时间，按类型三表 | 窄表：`metric_name, fingerprint, timestamp_ms, value`；标签在 `metrics_indexes`（`float`） |
| 标签 | `Attributes Map(String,String)` 内联，`Attributes['ip']` | `labels String`（JSON），需 JOIN `metrics_indexes` 后 `JSONExtractString(labels, 'key')`，或 `mapFromArrays(arrayMap(... JSONExtractKeysAndValues ...))` |
| 时间 | `TimeUnix DateTime64(9)`（ns） | `timestamp_ms Int64`（ms） |
| 指标类型 | 三表天然区分；sum 带 `IsMonotonic/AggregationTemporality` | 无类型表；`metrics_indexes.temporality` 实测全部 `Unspecified` |
| 直方图 | `BucketCounts`/`ExplicitBounds`/`Count`/`Sum` | **无直方图结构**（样本均为单值） |

### 1.2 实际数据现状（192.168.61.22，只读核查）

- `metrics_samples` 共 31 个指标；`edge_*` 仅 6 个：`edge_http_requests_total`、`edge_metric_errors_total`、`edge_nginx_http_current_connections`、`edge_node_info`、`edge_shared_dict_capacity_bytes`、`edge_shared_dict_free_space_bytes`；
- 另有 `scrape_duration_seconds`、`scrape_samples_scraped`、`scrape_samples_post_metric_relabeling`、`scrape_series_added`、`up` 及 `system_*` 主机指标；
- 标签键集合（全库）：`server_port, service_instance_id, service_name, url_scheme, state, hostname, version, name, host_name, os_type, device, direction, mode, mountpoint, type, protocol` —— **没有 `ip`、`route`、`node`、`code`**；Edge 指标的实例标识是 `service_instance_id = "127.0.0.1:16620"`。
- **未出现** `edge_http_latency`（histogram）、`edge_http_status`、`edge_bandwidth`、`edge_plugin_latency*` 等指标。
- **陷阱（实测）**：`metrics_indexes` 是 `ReplacingMergeTree`，未合并分片会产生重复行（`edge_http_requests_total` 2 行同 fingerprint，26 条样本直接 JOIN 变 52 行）→ 所有 JOIN 必须去重（`FINAL` 或 `GROUP BY metric_name, fingerprint` + `argMax(labels, timestamp_ms)`）。
- `metrics_samples_distributed` 存在 → 若 ClickHouse 为多分片集群，查本地表会漏分片，需确认用 `*_distributed` 还是本地表。

## 2. 结论：能否用 metrics_* 完成当前页面？

**能覆盖「标量指标」类页面，不能完整覆盖「直方图」类功能**；且当前实例的指标/标签覆盖不足，部分卡片即使适配也会空/不可用。

| 页面 / 端点 | 数据来源 | metrics_* 可否支持 | 说明 |
|---|---|---|---|
| 指标总览 · QPS / 采集错误率 | `edge_http_requests_total` / `edge_metric_errors_total`（counter） | ✅ | `_total` 后缀 + 窗口差分；需逐 fingerprint 差分后再汇总 |
| 指标总览 · 连接状态 | `edge_nginx_http_current_connections`（gauge，`state`） | ✅ | 需 JOIN 标签取 `state`；同 fingerprint 逻辑等价 Attributes |
| 指标总览 · 基础设施（字典容量/剩余、scrape_*、up） | gauge/counter 标量 | ✅ | 实际库中均有这些指标 |
| 指标总览 · **平均耗时 / 快速响应占比 / 耗时区间分布** | `otel_metrics_histogram`（`edge_http_latency`） | ❌ 当前定义不可支持 | `metrics_*` 无 histogram 桶；只能隐藏/提示「数据源不支持」，除非 exporter 另行产出桶级指标 |
| 指标查询页 · 指标名、时序曲线 | 标量指标 | ✅ | counter/gauge 路径均可翻译（旧版实现逻辑） |
| 指标查询页 · 路由统计（QPS/带宽/错误率） | `edge_http_requests_total` / `edge_bandwidth` / `edge_metric_errors_total`（标签 `route/ip`） | ⚠️ 结构可翻译；**当前实例缺 `edge_bandwidth` 且无 `route` 标签** | 取决于真实 exporter 是否输出这些标签；需确认 |
| 指标查询页 · 路由统计 · 延迟 / 状态码分析 | histogram / `edge_http_status` | ❌ / ⚠️ | 延迟依赖 histogram；状态码依赖 `edge_http_status`（当前实例无） |
| 时间对比（今日/本周） | `edge_http_requests_total` 累计 counter | ✅ | 窗口差分，不依赖直方图 |
| 节点健康 · 在线状态 | `up`；`last_seen_ts` | ✅ | 需要 `ip` 标签；实际库仅有 `service_instance_id`，需确认映射 |
| 节点健康 · 字典内存 | `edge_shared_dict_*` + `name/ip` | ✅ 部分 | 需 `name`（有）与 `ip` 映射 |
| 指标集群/节点筛选、unmanaged | `Attributes['ip']`（`metrics.py::_resolve_filter` 直接查表） | ⚠️ 需标签映射 | `Attributes['ip']` 需替换为旧表表达式；实际库无 `ip` 标签 |
| ClickHouse 配置页测试连接 / 数据源横幅 | `SELECT 1` + `source_ok` | 需增强 | 测试连接应校验表结构；`source_ok=false` 应区分「连接失败 / 查询失败（缺表）」 |

## 3. 方案设计

### 3.1 自动 schema 探测（按当前激活连接）

- 新增 `backend/app/services/metrics_schema.py`（或并入 `clickhouse_client`）：
  - `detect_schema()`：查 `system.tables WHERE database = currentDatabase()`；判定：
    - `otel`：存在 `otel_metrics_gauge` + `otel_metrics_sum`（`otel_metrics_histogram` 单独作为 `has_histogram` 能力位）；
    - `metrics`：存在 `metrics_samples` + `metrics_indexes`；
    - 两者都有：优先 `metrics`（当前 exporter 写入的新表）；两者皆无：`unknown`。
  - 探测结果按 `clickhouse_client._config_version` 缓存，配连接切换/保存 `invalidate()` 时失效（与现有一致）。
  - 不新增配置字段（自动探测；schema 是数据库属性而非连接偏好）。
  - 若选择 `metrics` 且存在 `metrics_samples_distributed`/`metrics_indexes_distributed`（Distributed 引擎），按探测选用分布式表（规则待确认，见 §5）。
- `active_target()` 保持；`/metrics/summary` 增加元信息：`data_schema: "otel"|"metrics"|"unknown"`、`capabilities: {histogram: bool}`。

### 3.2 查询层：dialect 抽象，API 契约不变

不复制两套 API/前端逻辑；在 `metrics_service.py` 引入 schema 适配层，所有查询函数按 dialect 生成 SQL：

- `OtelSchema`（现有 SQL 原样保留，回归零变化，先满足现有测试与 SQL 形态守卫）；
- `MetricsSchema`（新增，参考 `9faeb968` 旧实现）：

统一翻译规则：

| 逻辑 | OTel 实现 | metrics_* 实现 |
|---|---|---|
| 表引用 | `otel_metrics_gauge` / `otel_metrics_sum` / `otel_metrics_histogram` | `metrics_samples AS s` + 去重标签子查询 `(SELECT metric_name, fingerprint, argMax(labels, timestamp_ms) AS labels, argMax(temporality, timestamp_ms) AS temporality FROM metrics_indexes GROUP BY metric_name, fingerprint) AS i ON s.metric_name=i.metric_name AND s.fingerprint=i.fingerprint` |
| 属性访问（`ip/state/type/route/...`） | `Attributes['key']` | `JSONExtractString(i.labels, 'key')`；`ip` 走兼容函数（下条） |
| `ip` 映射 | `Attributes['ip']` | 优先 `JSONExtractString(labels,'ip')`；缺省取 `splitByChar(':', service_instance_id)[1]`（或可配置 label 名；需确认） |
| 时间 | `TimeUnix`（DateTime64） | `fromUnixTimestamp64Milli(s.timestamp_ms)`；过滤 `s.timestamp_ms > (toUnixTimestamp(now()) - since) * 1000`；分桶 `toUnixTimestamp(toStartOfInterval(toDateTime(intDiv(timestamp_ms,1000)), INTERVAL ... SECOND))` |
| 值 | `Value` | `s.value` |
| 分组/逐序列 | `GROUP BY Attributes` | `GROUP BY fingerprint`（等价标签集） |
| counter 判定 | `otel_metrics_sum` + `IsMonotonic=1`；fallback `_total` | `temporality='Cumulative'` → `labels.__temporality__='Cumulative'` → `_total` 后缀 → **已知 counter 名单**（`edge_bandwidth`、`edge_http_status` 等，随真实 exporter 校准） |
| histogram | 三表查询 | 不可用：`has_histogram=false` 时 avg-latency/fast-ratio/route 延迟返回空 + 能力位；不伪造数据 |

- `metrics.py::_resolve_filter` 的 `unmanaged` 查询（直接写了 `otel_metrics_gauge`）改走同一 dialect。
- 现有 OTel SQL 尽量不动；若为统一模板必须改动，必须以现有 `test_metrics_*` + SQL 形态守卫全绿为前提（先跑当前全量相关测试确认基线）。

### 3.3 错误可见性（顺带修此前的误导文案）

- `clickhouse_client.execute_query` 保留最近失败原因（线程局部或返回结构）；`query_summary`/`summary` 端点返回 `source_error`（如「表 otel_metrics_gauge 不存在，当前库识别为 metrics_* 数据源」）。
- 前端横幅区分：
  - 连接不可用 → 「无法连接 ClickHouse（host:port）」
  - 连接可用但查询失败/表缺失 → 「指标查询失败：<原因>（当前库未检测到指标表）」
- 「测试连接」端点（`clickhouse_config._try_connect`）：除 `SELECT 1` 外检查 `system.tables` 是否识别到任一 schema，返回 `detected_schema` 与缺失表说明；避免再次出现「测试成功、总览报无法连接」。

### 3.4 前端能力适配

- `api/metrics.ts` / stores（`metricsDashboard.ts`、`metrics.ts`）接收 `data_schema`、`capabilities`、`source_error`，透传 `sourceOk` 语义（连接/查询成功）。
- `MetricsDashboard.vue`：
  - `capabilities.histogram === false` 时：平均耗时 / 快速响应占比 / 耗时区间分布卡与相关图给出明确占位「当前 ClickHouse 数据源（metrics_* 旧表）不支持直方图指标」，不显示为 0 或报错；
  - 其余卡片正常渲染。
- `Metrics.vue`：路由统计的延迟视图、平均耗时/快速响应 tab 同样处置；状态码/top 路由在无数据时走既有空态（需确认文案）。
- 不改变 `MetricsSourceBanner` 现有「仅明确 false 显示」的触发约定；新增错误种类单独展示。

## 4. 测试与验收

- 单元测试（TDD，新增 `backend/tests/test_metrics_legacy_schema.py`）：
  - schema 探测四态（仅 otel / 仅 metrics / 都有 / 都无）；
  - 每个查询函数的 legacy SQL 形态 + 结果映射（mock `execute_query`）：时间过滤为 ms、JOIN 去重子查询、`JSONExtractString` 标签、counter/gauge 分流、`fingerprint` 分组；
  - summary 的 gauge/counter 汇总与 OTel 语义等价（同数据对照）；
  - `has_histogram=false` 的能力位与各端点返回（avg-latency/fast-ratio 空 + 不误报）；
  - `_resolve_filter` unmanaged 在 legacy 下用标签表达式；`ip` 映射函数（有 ip / 仅 service_instance_id / 都没有）。
  - 现有 OTel 测试（`test_metrics_service.py`、`test_metrics_api.py`、`test_metrics_cluster_filter.py`、`test_clickhouse_ux.py`、`test_fast_ratio*`、`test_avg_latency*`）必须零改动全绿（若为抽象改 SQL，守卫断言同步审阅）。
- 前端：store 能力位、`MetricsDashboard`/`Metrics` 占位态组件测试；`vue-tsc -b`、vitest 相关域。
- 真机验收（`192.168.61.22` 的 `esapm`）：切到该连接后
  - `/api/v1/metrics/summary` 返回 `data_schema: "metrics"`、`source_ok: true`，QPS/连接/基础设施有值、无「无法连接」横幅；
  - 指标总览页人工核对；直方图卡显示不支持提示；
  - 切换回 OTel 连接（如 `192.168.100.42` 的 `esapm_metrics`）功能不变。
- 手工 SQL 冒烟脚本（不进 CI，类似现有 real-CK 模式）记录在验收证据里。

## 5. 需要你裁决 / 确认的点

1. **目标实例的数据覆盖**：`192.168.61.22` 实测只有 6 个 `edge_*` 标量指标，没有 latency/status/bandwidth、没有 `route/node/code` 标签。是「换回旧 exporter 后只有这些」还是「线上实际 exporter 会输出更全」？若只有这些，则路由统计/状态分析/延迟类在当前库上无数据属预期（走空态），仍需把可显示的部分接通。
2. **直方图类功能处置**：`metrics_*` 无桶数据 → 平均耗时/快速响应占比/耗时区间分布是否同意「显示明确的『数据源不支持』占位」而不是隐藏或显示 0？（推荐占位，用户可知原因。）
3. **`ip` 标签映射**：实际数据没有 `ip`，只有 `service_instance_id: "127.0.0.1:16620"`。节点/集群筛选、节点健康、unmanaged 的 IP 应如何取？（改 exporter 加 `ip` 标签 vs 平台按 `service_instance_id` host 部分 vs 配置映射；`127.0.0.1` 与平台节点 IP 显然不等，需你确认数据真实部署的 `service_instance_id` 内容。）
4. **Distributed 表**：该库有 `metrics_samples_distributed`/`v_metrics_distributed`；多分片部署下是否统一查 Distributed 版本？（推荐探测到 Distributed 表优先用；单节点两者等价。）
5. **schema 选择策略**：自动探测（推荐）+ 可选 `clickhouse.yaml` 每连接 `schema` 字段？还是只自动探测？
6. **counter 判定名单**：旧 exporter 的 `temporality` 全是 `Unspecified`；除 `_total` 外是否需要一份已知 counter 名单（`edge_bandwidth`、`edge_http_status` 等）？若需要，请提供 exporter 实际指标清单/类型。
7. **范围**：是否把「测试连接校验表结构 + 错误文案区分」并入同一变更，还是单独拆分（推荐并入同一 change，因为本次事故即由「测试连接只 SELECT 1」引发）。

## 6. 预估实施批次（获批并建 openspec change 后）

| 批次 | 内容 | 风险 |
|---|---|---|
| B1 | openspec change（spec/design/tasks）先行 | 无 |
| B2 | schema 探测 + dialect 骨架 + OTel 路径保真（现测全绿） | 低-中 |
| B3 | metrics_* 标量查询实现（names/time-series/summary/connection-states/route 标量/status/time-comparison/node-health/filter） | 中 |
| B4 | 直方图能力位 + API 元信息 + 前端占位/横幅/错误透传 | 中 |
| B5 | 测试（单测 + 守卫）、真机双数据源验收、手册更新、归档 | 无 |


## 7. 决策落定（2026-12-18，用户批准后实施）

1. 指标数据后续灌入后补齐；按实际 exporter 清单校准已知 counter 名单。
2. 直方图类卡先「占位」（平均耗时/快速响应占比/分布条/路由统计延迟视图显示「当前数据源不支持直方图指标」）。
3. `ip` 标签兜底：优先 `labels.ip`，缺省取 `labels.service_instance_id` 冒号前的 host 部分。
4. Distributed 表：仅在存在 `*_distributed` 且 `system.clusters` 分片数 > 1 时使用，单分片用本地表（当前 192.168.61.22 为单分片单副本，实测等价）。
5. schema 选择：自动探测，同库两套都有时优先 `metrics_*`，不加配置字段；配置变更（`invalidate()`）后重探。
6. counter 判定：`temporality` 列 → labels `__temporality__` → `_total` 后缀 → 已知名单（`edge_bandwidth`、`edge_http_status`）。
7. 「测试连接校验表结构 + 错误文案区分」单独拆变更，不并入本变更。

实现与验证记录见 `openspec/changes/metrics-dual-schema/`。
