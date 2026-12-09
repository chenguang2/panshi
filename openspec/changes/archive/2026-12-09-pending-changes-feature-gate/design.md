# Design: pending-changes-feature-gate

## D1 特性键与缺省

- 键名 `pending_changes`；`features.yaml` 显式写 `pending_changes: true`（文档化可选项，可改 false 关闭）。
- 缺省语义沿用 `feature_enabled()`：键未列出 → `true`（opt-out）；前端 `featuresStore.has()` 同口径（`!== false`）。
- `KNOWN_FEATURES` 白名单新增 `pending_changes`（未知键严格报错；`/system/features` 的 `features` 负载自动透出）。

## D2 四层接线（AGENTS #61）

| 层 | 落点 | 说明 |
|---|---|---|
| ① 后端 | `KNOWN_FEATURES` + features.yaml | **端点级门控 N/A**：本页无自有 API（只读聚合 `/clusters` + 各域列表 + 既有发布端点），各域端点由自身特性键门控；本页关闭只影响展示入口，不影响任何 API 可达性。该 N/A 在 spec 场景中显式声明，防未来误判「漏接」。 |
| ② 前端路由 | `router/index.ts`：删除静态 `pending-changes` 路由，迁移至 `featureRouteMap.pending_changes` | 关闸 → 路由不注册 → 深链落 catch-all（既有 feature-gated 深链行为由 `isOnBootstrapPlaceholder` 兜底，无需新增逻辑） |
| ③ 侧栏菜单 | `AppSidebar` 菜单项 += `feature: 'pending_changes'` | 与 `edge_client`/`tools` 同款条目形态（permission 键保持 `clusters` 不变） |
| ④ 执行路径 | `utils/commandRegistry.ts`：`collectCommands` 于构造时按 `featuresStore.has('pending_changes')` 过滤该动作 | ⌘K 关闭后不再出现「打开待发布聚合页」，否则会跳到已关闭页面 |

## D3 守卫与测试

- 后端 `tests/test_features.py`：KNOWN_FEATURES 含 `pending_changes`；未配置时 `feature_enabled('pending_changes')` 为 True。
- 前端新守卫 `src/router/__tests__/pendingChangesGate.source.test.ts`：四层接线源码断言（features.yaml 键 / KNOWN_FEATURES / featureRouteMap 条目且静态 children 不再含 pending-changes / AppSidebar feature 键 / commandRegistry 门控）。
- `AppSidebar.test.ts`：`pending_changes: false` 时菜单隐藏、true 时显示。
- `router/__tests__/index.test.ts`：既有 featureRouteMap 断言扩展（若断言全量键集合则需同步）。
- 真机：features.yaml 关闭 → 侧栏无菜单 + 深链 404 占位 + ⌘K 无该动作；打开 → 全部恢复（mtime 热加载，刷新生效）。

## D4 非目标

- 页内按域裁剪（某域特性关闭时隐藏对应行）——独立议题（D-2）。关闸只隐藏整页。
