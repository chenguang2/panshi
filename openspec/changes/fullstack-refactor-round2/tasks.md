# Tasks

> 验收口径：每批结束跑定向用例 + `npx vue-tsc -b` + `npx eslint <改动文件>`（0 error）；批 A 收口 `npx vitest run --maxWorkers=4` + `npm run build`；批 C 追加 `TEST_DB_BACKEND=pg uv run pytest tests/test_pg_dialect_smoke.py -q` 与后端全量。
> 基线（round-2 §1）：后端 3280 passed；前端 250 文件 / 3640 用例全绿；vue-tsc 0 error；build 绿。

## 1. 批 A · 前端节点清单与单点收口（零行为变化）

- [x] 1.1 守卫 RED：`clusterNodesFullFetch.source.test.ts` 改为扫描 `views/ + components/` 全量、禁止 `api.get(.../nodes)` 内联（断言先失败，列出 13 处命中）
- [x] 1.2 守卫 RED：`dnsConfigParseSingleSource` 增「全仓除 `utils/dnsConfig.ts` 外禁止定义 `parseDnsConfig`」（先失败于 `DnsQueryFormModal.vue:601`）
- [x] 1.3 R2-01 删除链路 ×5：`StaticResourceList` / `DnsQueryList` / `ServerCertList` / `StreamProxyList` / `DnsUdpProxyList` 的 `deleteXxx` 改 `await fetchAllClusterNodes(cluster_id)`（保留 `status` 等字段映射与 try/catch 语义）
- [x] 1.4 R2-01 下拉/统一 ×8：`EdgeClient` ×3、`ConfigDiff` ×1、`NodeTaskCenter` ×1（原 100）、`EdgeEnv` ×1、`StreamProxyFormWizard` ×2（原 `PAGE_SIZE_DROPDOWN`）
- [x] 1.5 R2-02：`DnsQueryFormModal` 本地 `parseDnsConfig` → `hydrateDomainsFromConfig`（两处调用点同步）
- [x] 1.6 R2-05：`utils/format.ts` 增 `formatClock()` + 单测；替换 7 处（`EdgeAutostart` ×2、`NodeList`、`useProgressModal`、`useClusterNodes`、`useClusterUtils` ×2）
- [x] 1.7 批 A 收口：守卫转绿 + 定向组件测试（5 个删除页 + 受影响 4 页）+ `vue-tsc -b` + vitest 全量 + build；真机点 5 个删除弹窗（localhost:12345，admin/panshi123）确认节点清单正常

## 2. 批 B · 后端机械项与文档

- [x] 2.1 BE-14：新建 `services/static_storage.py` 持有 `BASE_STORAGE_DIR`；`api/v1/cluster_static_resources.py` 改为再导出；`services/batch_delete.py` 改从 service 导入（`pytest -k "batch or static"` 回归）
- [x] 2.2 BE-18：`clusters.py:454`、`cluster_nodes.py:126` 的 `last_execution` 改 naive `datetime.utcnow().isoformat()`
- [x] 2.3 R2-04：`features.yaml` `concurrency` 段注明 `max_playbooks` 需重启生效
- [x] 2.4 R2-07：`AGENTS.md` #53 补归档勾选约定（`[-]` = 决定不做）
- [x] 2.5 DOC-1：`AGENTS.md` #30 的「1622 passed / 3:19」标注为 2026-09-17 历史基线
- [x] 2.6 批 B 收口：定向 pytest + 后端全量 + ruff/日志噪声检查；提交

## 3. 批 C · 索引（schema，独立）

- [x] 3.1 RED：后端测试断言 10 个索引在隔离库中存在（`PRAGMA index_list` 或 `inspect(engine).get_indexes`），先失败
- [x] 3.2 GREEN 模型层：`route/upstream/node/stream_proxy/ssl_certificate/static_resource` 的 `cluster_id`、`install_task` 的 `cluster_id`/`status`、`sys_audit_log` 的 `created_at`/`action` 补 `index=True`
- [x] 3.3 GREEN 迁移层：`core/migrate.py` 增 10 条 `_ensure_index(...)`（命名 `idx_<table>_<col>`，幂等）
- [x] 3.4 批 C 收口：PG 方言冒烟 + 后端全量 + 存量库迁移实测（隔离库 + PG 各一次）；提交

## 4. 收口与归档

- [x] 4.1 三批提交后核对 `git diff --cached` 与提交信息一致；lint-staged 重写后重跑 vue-tsc/vitest（AGENTS 提交约定）
- [x] 4.2 `openspec validate fullstack-refactor-round2` → 0 error
- [x] 4.3 归档变更 + `docs/refactoring/fullstack-audit-deepseekgo-2026-12-02.md` 标注各项落地状态

## 5. 验收证据（2026-12-02）

- 批 A：`vue-tsc -b` 0 error；全量 vitest 250 文件 / 3644 passed（1 例 PluginSwitches 隔离复跑 30 passed，CPU 争抢波动）；`npm run build` 绿；真机 5 个删除弹窗（静态资源 / DNS 代理路由 / 四层代理 / DNS UDP 代理 / SSL 服务器证书）均渲染节点清单，实际请求 `/clusters/{id}/nodes?page=1&page_size=500`，未提交任何写操作。
- 批 B：`tests/test_layering_guard.py`（含 AST 反向验证）+ batch_delete_static_resources + upload_and_sshpass_hardening 23 passed。
- 批 C：`tests/test_index_coverage.py` 10 passed（模型层 / 存量迁移 / 幂等不双建）；PG 方言冒烟 12 passed。
- 全量：后端 3295 passed / 11 skipped（基线 3280，+15）；前端 3645 用例。
- 提交：`c4d72239`（批 A）、`47080c75`（批 B）、`b724d9d5`（批 C）。lint-staged 重写后已复跑 vue-tsc + 守卫用例全绿。
