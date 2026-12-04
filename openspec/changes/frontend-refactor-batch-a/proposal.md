# Proposal

## Why

阶段 1 只读盘点（`docs/refactoring/frontend-refactor-inventory-2026-12-04.md`，2026-12-04 用户批复）发现三处低风险机械收敛点：① 节点全量守卫正则漏链式换行调用，`ClusterDetailModal` 内联单页 `page_size=500` 拉节点漏网（P1-1）；② `resource-cells` 三个零生产引用孤儿组件被测试续命、`views/clusters/` 残留仅剩一个测试文件与死 helper（P2-3/P2-4）；③ 硬编码色值 260 处无口径约束（P2-6）。本批为「批 A（低风险机械）」，批 B（发布循环收敛）、批 C（yaml 收敛）另立变更。

## What Changes

- `ClusterDetailModal.vue` 节点装载改走共享 `fetchAllClusterNodes`（弃内联单页请求，错误态沿用现有清空兜底）
- `clusterNodesFullFetch.source.test.ts` 守卫正则收紧：匹配 URL 模板本体（不依赖 `api.get(` 前缀），排除 `src/api/` 与 `useClusterUtils.ts` 自身——链式换行不再绕过（TDD：收紧后先在当前代码上 RED）
- 删除 `resource-cells` 三个零生产引用组件 `IndexCell` / `RouteMethodsCell` / `UpstreamTargetsCell` 及各自专属测试；`cells.source.test.ts` 的 CELL_FILES 收窄为 `NodeStatusCell`（仍在用）；三个旧符号按 `zeroConsumerCleanup` 守卫范式钉入「不得回流」清单；`NodeList.vue:191` 陈旧注释同步改写（措辞避开旧符号名，#93⑧）
- `views/clusters/__tests__/ClusterTabSharedForms.source.test.ts` 迁至 `src/views/__tests__/`，删除指向空目录的 `src()` 死 helper，删除空目录
- `AGENTS.md` 新增关键约定（色值 token 口径）：生产代码新增色值一律走 CSS 变量 token（SVG 图标 fill 等字面量场景例外）；存量 260 处 hex 不专项批量替换、触碰才改（同 #27 增量治理口径）

## Capabilities

### New Capabilities

（无）

### Modified Capabilities

（无——本批为纯实现收敛 / 死代码清理 / 守卫加强 / 文档口径，无 spec 级行为变更；`shared-publish-flow` 既有「确认弹窗节点清单全量拉取」需求的消费链路本已合规，本批只是把集群详情弹窗与守卫实现面收进 AGENTS #96 既定规则。`.openspec.yaml` 设 `skip_specs: true`。）

## Impact

- `frontend/src/components/ClusterDetailModal.vue`
- `frontend/src/views/__tests__/clusterNodesFullFetch.source.test.ts`
- `frontend/src/components/resource-cells/`（3 组件 + 3 专属测试 + `cells.source.test.ts` 收窄）、`frontend/src/composables/__tests__/zeroConsumerCleanup.source.test.ts`（追加 3 符号）、`frontend/src/views/NodeList.vue`（注释改写）
- `frontend/src/views/clusters/`（测试迁移 + 删空目录）
- `AGENTS.md`（追加一条关键约定）
- 验证面：`npx vue-tsc -b` + `npx vitest run --maxWorkers=4`（波动判定协议）+ 守卫定向复跑 + 真机验收（12345 集群详情弹窗节点列表）
