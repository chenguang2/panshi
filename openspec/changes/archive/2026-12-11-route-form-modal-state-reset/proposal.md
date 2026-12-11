# Proposal: route-form-modal-state-reset

## Why

路由编辑弹窗常驻 DOM（`.modal-overlay` 仅 `display:none`，不卸载），子组件内部状态跨会话存活，产生两处泄漏（2026-12-11 用户实机发现 + 代码审计）：

1. **高级匹配跨路由泄漏**：先编辑带条件的路由（如 `50001-static`，2 条 vars）→ 关闭 → 再编辑无条件的路由（如 `50001-config-js`，`vars=[]`），高级匹配页**仍显示上一条路由的 2 条规则**。根因：`RouteAdvancedMatch` 的 `modelValue` watch 有「空 vars + 已有规则 → 直接 return」的防误清守卫（`1230cc55`，2026-04-28 引入），把上一会话的残留保护了起来。危害：仅显示错误；但用户若触碰任何规则行，`buildVarsFromRules()` 会把「残留 + 新改动」一起 emit，保存即污染数据。
2. **插件组选择泄漏进新建路由**：编辑带 `plugin_config_ids` 的路由 A → 关闭 → 新建路由，「插件组」tab 仍勾着 A 的组。根因：`RouteFormModal` 的 visible watch **新建分支漏重置 `pluginConfigIds`**（编辑分支有重置）。危害：无需任何交互，保存新路由时 `plugin_config_ids` 直接带上 A 的插件组——**纯数据污染**。

「插件管理」tab（PluginSelector）经排查**无泄漏**：`form.plugins` 两分支均重置，且组件对 `modelValue` 无条件重同步。

## What Changes

- `RouteFormModal.vue`：
  - `RouteAdvancedMatch` 挂载点加 `:key`（会话计数器，每次打开弹窗递增），**组件随会话整体重挂载**，子组件内部状态（rules/jsonText 等）结构上不可能跨会话存活；会话内的「防误清」守卫保持原样。
  - visible watch 新建分支补 `pluginConfigIds.value = []`。
- 回归测试（新文件 `routeFormModalStateReset.test.ts`，不扩 992 行的既有大文件——#99②）：
  - 编辑带 2 条 vars 的路由 → 关闭 → 编辑空 vars 路由 → 高级匹配 **0 条**（修复前红）；
  - 编辑带插件组的路由 → 关闭 → 新建路由 → 提交载荷 `plugin_config_ids = []`（修复前红）。

## Impact

- 仅 `frontend/src/components/RouteFormModal.vue`（模板 1 行 + watch 1 行）+ 新测试文件。
- 零后端改动、零 API 变化；发布链路与 `RouteAdvancedMatch` 会话内逻辑不动。
