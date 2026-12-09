# Tasks: pending-changes-feature-gate

## 1. 后端（层①）

- [x] 1.1 `KNOWN_FEATURES` += `pending_changes`；features.yaml 增 `pending_changes: true`（带注释：false 关闭本页入口，端点不受影响）
- [x] 1.2 `tests/test_features.py`：白名单含新键 + 未配置时 `feature_enabled` 缺省 True

## 2. 前端三层（②③④）

- [x] 2.1 路由：删除静态 `pending-changes` children，迁入 `featureRouteMap.pending_changes`（沿用 `clusters` 权限）
- [x] 2.2 侧栏：菜单项加 `feature: 'pending_changes'`
- [x] 2.3 ⌘K：动作条目声明 `feature` 键 + `filterCommandsByFeature` 由 GlobalSearch 过滤（as-built：保持 commandRegistry 纯数据无 store 依赖，与侧栏 navMeta 同模式）

## 3. 测试与守卫

- [x] 3.1 新守卫 `router/__tests__/pendingChangesGate.source.test.ts`（四层接线 + 静态路由不得回流）
- [x] 3.2 `AppSidebar.test.ts` 门控两用例（false 隐藏 / true 显示）；`router/__tests__/index.test.ts` 既有断言同步
- [x] 3.3 真机：关闭 → 菜单/深链/⌘K 三处均消失；开启 → 恢复（截图）

## 4. 收口

- [x] 4.1 `npx vue-tsc -b` EXIT 0 + 全量 vitest 零失败 + 后端 features 测试
- [x] 4.2 `openspec validate --all` 收口 + tasks 勾选
