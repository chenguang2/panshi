# Proposal

## Why

第一轮全平台重构（`fullstack-refactor-fullplatform`，2026-12-02 归档）已交付：后端 3280 用例全绿、PG 方言冒烟 12 绿、vue-tsc 0 error、vitest 250 文件 / 3640 用例全绿、build 绿。第二轮的独立复核（`docs/refactoring/fullstack-audit-deepseekgo-2026-12-02.md`）在核验一轮 49 项基础上补扫出 8 项新问题，其中唯一带**正确性**性质的是 R2-01：

**节点清单截断**。后端 `/clusters/{id}/nodes` 默认 `page_size=20`；前端 13 处内联单页拉取里 10 处不传分页参数，其中 **5 处直接把结果喂给删除确认弹窗的节点清单**（静态资源 / DNS 代理路由 / SSL 证书 / 四层代理 / DNS UDP 代理）。集群超过 20 节点时，删除弹窗静默只显示前 20 台，用户点「全选」也删不到其余节点，界面无任何提示——与 route-management-ux-batch1 那次「路由删除确认只拉一页」是同一类事故，只是这五个资源页从未被纳入守卫 `clusterNodesFullFetch.source.test.ts`（现只点名 4 个消费方）。

其余为一致性/可维护性：`DnsQueryFormModal` 自写同名 `parseDnsConfig`（第 4 个 dns hosts 解析点，未纳入单点）；7 处执行日志时间戳直出浏览器 locale；`services/batch_delete.py` 反向 import 路由层常量；`install_task`/`sys_audit_log` 等高频过滤列无索引；`features.yaml` 的 `max_playbooks` 需重启生效但未写明；归档 `tasks.md` 的 `[x]` 混用「已实施/决定不做」。

## What Changes

- **批 A · 前端节点清单与单点收口**（零行为变化，`BEHAVIOR_POLICY=行为冻结`）
  - R2-01：5 处删除确认链路（`StaticResourceList` / `DnsQueryList` / `ServerCertList` / `StreamProxyList` / `DnsUdpProxyList`）改走 `fetchAllClusterNodes`；3 处下拉（`EdgeClient` ×3、`ConfigDiff`）与 `NodeTaskCenter` 一并统一；`EdgeEnv` / `StreamProxyFormWizard` 的 `PAGE_SIZE_DROPDOWN=500` 单页写法同改（守卫不留白名单）。
  - 守卫扩围：`clusterNodesFullFetch.source.test.ts` 从点名 4 个消费方 → 扫描 `views/ + components/` 全量，且禁止**无 params** 的 `/clusters/{id}/nodes` 调用。
  - R2-02：`DnsQueryFormModal` 本地 `parseDnsConfig` 改名 `hydrateDomainsFromConfig`（表单展开职责不与通用解析合并）；守卫扩为「全仓除单点外禁止同名 `parseDnsConfig`」。
  - R2-05：`utils/format.ts` 增 `formatClock()`（固定 `HH:mm:ss`），替换 7 处 `new Date().toLocaleTimeString()`。
- **批 B · 后端机械项与文档**
  - BE-14：`BASE_STORAGE_DIR` 从 `api/v1/cluster_static_resources` 迁到 service 侧常量，消除 `services/batch_delete.py` 反向依赖。
  - BE-18：`last_execution` 两处 aware UTC → naive UTC（与全库口径归一）。
  - R2-04：`features.yaml` 的 `concurrency` 段注明 `max_playbooks` 需重启生效、`batch_action` 即时生效（不改代码：重建信号量会在飞任务计数不一致）。
  - R2-07：AGENTS #53 补归档勾选约定（`[-] 决定不做：原因`，`[x]` 只表示已落地）。
  - DOC-1：AGENTS #30 的「1622 passed / 3:19」标注为 2026-09-17 历史基线（现值 3280 / 10:19）。
- **批 C · 索引（schema，独立一批）**
  - R2-03：只补高收益索引——`route/upstream/node/stream_proxy/ssl_certificate/static_resource` 的 `cluster_id`，`install_task(cluster_id)`、`install_task(status)`，`sys_audit_log(created_at)`、`sys_audit_log(action)`；模型侧 `index=True`（新库建表生效）+ `migrate._ensure_index`（存量库幂等补建，沿用 `ps_cluster.group_name` / `ps_config_version` 既有范式）。
- **显式不做**（复核文档 §6 已登记理由）：BE-19（N+1，≤18 集群毫秒级）、BE-15（diff 镜像收编需改对比口径）、FE-13（63 个未用导出类型的批量判定）、R2-06（`useClusterUtils` 1479 行仅观察）、R2-08（Monaco worker chunk 属懒加载常态）；XL-09（SSE 词表单点）与 XL-10（`in_inventory` 未知语义）另立/待裁决。

## Capabilities

### New Capabilities

（无——行为冻结的纯重构；`skip_specs: true`）

### Modified Capabilities

（无）

## Impact

- **前端**：`views/{StaticResourceList,DnsQueryList,ServerCertList,StreamProxyList,DnsUdpProxyList,EdgeClient,ConfigDiff,EdgeEnv,NodeTaskCenter}.vue`、`components/{StreamProxyFormWizard,DnsQueryFormModal}.vue`、`utils/format.ts`、`views/__tests__/clusterNodesFullFetch.source.test.ts`、`views/__tests__/dnsConfigParseSingleSource.source.test.ts`（或同族守卫）
- **后端**：`api/v1/cluster_static_resources.py`、`services/batch_delete.py`（+ 新常量位置）、`api/v1/clusters.py`、`api/v1/cluster_nodes.py`、`app/models/{cluster,node_task,system}.py`、`core/migrate.py`、`features.yaml`
- **文档**：`AGENTS.md`（#30 基线标注、#53 勾选约定）
- **测试**：批 A 走组件测试 + 守卫（RED→GREEN）；批 C 补「索引存在」断言并跑 `TEST_DB_BACKEND=pg tests/test_pg_dialect_smoke.py`；收口跑 vue-tsc + vitest 全量 + build + 后端全量
- **运维面**：批 C 会在存量 SQLite/PG 上执行 `CREATE INDEX IF NOT EXISTS`（幂等、数据量小、秒级）
