# Proposal

## Why

第一轮审计（knip）报「63 个未用导出类型」，当时裁决为「另立，逐项按零引用规则裁决」，2026-12-02 用户改为「立项清点」。

本次用独立脚本 `scripts/audit-unused-exports.py` 重新扫描（口径与 knip 不同，见 §口径），结果为：

- **A 全仓 0 引用 → 可删：4 个**；
- **B 仅本文件引用 → 应去掉 `export` 关键字（保留类型）：129 个**；
- C 有跨文件引用 → 保留：153 个。

### 口径差异（为什么不是 63）

knip 的 "unused exported type" 与本次分类不同：knip 会把「仅在本文件内使用」「被 barrel 再导出」「在测试 helpers 中使用」等情况按各自规则归类；本次统一按「**排除定义行后的全仓文本引用数**」二分：0 引用可删 / 只剩本文件引用则去 export。两者不是同一集合，本变更以本仓库脚本结果为准（可重复、可复核）。

## What Changes

- **A（删除 4 个）**：`e2e/helpers/destructiveFlow.ts::BatchDeleteContract`、`src/composables/useCardClusterGrouping.ts::CardRowsRef`、`src/api/relay.ts::RelaySshdSetupRequest`、`src/composables/useTopologyPopover.ts::TopologyPopover`；
- **B（去 `export` 129 个）**：按脚本清单逐个去掉 `export` 关键字，类型保留为模块内私有（降低意外耦合面）；
- 新增 `scripts/audit-unused-exports.py`（可复跑的清点工具，输出 A/B/C 三类 + `--json`）；
- 顺带清理因删除类型而变成未用的 import（`useCardClusterGrouping.ts` 的 `type Ref`）。

## Capabilities

### New Capabilities

（无——`skip_specs: true`，纯类型导出面收敛，无运行时行为）

### Modified Capabilities

（无）

## Impact

- 前端：54 个文件（`.ts` / `.vue`），全部为「删 export 关键字 / 删私有类型 / 删未用 import」，**零运行时改动**。
- 验证：`npx vue-tsc -b` 0 error（证明无跨文件引用被误删）、`npx eslint` 改动文件 0 error、`vitest` 全量、`npm run build`。
- 不做：不动 C 类（有跨文件引用）；不批量删除「类型文件里的公共契约」（它们会被 C 类引用捕获，保留）。
