# Design: route-form-modal-state-reset

## 1. 泄漏机制

`RouteFormModal` 根节点 `.modal-overlay` 用 `:style="display: visible ? 'flex' : 'none'"` 控制显隐——**弹窗常驻 DOM**。重置逻辑全部在 `watch(() => props.visible)`（打开时回填 `form.*`），能覆盖 form 自身字段；但两类状态在它的覆盖范围之外：

1. 子组件 `RouteAdvancedMatch` 的内部 `rules`（父组件只持有 `form.advancedMatch.vars`，子组件不随父值同步清空——其 watch 有防误清守卫）；
2. `pluginConfigIds` ref（新建分支漏重置，编辑分支有）。

## 2. 修复选型

**选中：会话 key 重挂载（Fix 1）**。备选是改子组件 watch（空 vars 时清空 rules）——但该守卫存在的理由是防「父组件瞬时空值冲掉会话内编辑」，改守卫要重新论证所有时序；`:key` 重挂载让「跨会话」在结构上不可能，且**完全不动**会话内逻辑（风险最小、行为最可预期）。

`sessionCounter` 在 visible=true 分支自增，`:key="formSession"` 挂在 `RouteAdvancedMatch` 上。jsonText/jsonMode 等其他内部状态一并随重挂载复位（顺带修掉「上一会话停留 JSON 模式」的小泄漏）。

**Fix 2**：新建分支补 `pluginConfigIds.value = []`，与编辑分支对齐。

## 3. 测试策略（新文件，不扩既有 992 行大文件）

沿用 `RouteFormModal.test.ts` 的既有范式（`@/api` mock URL 感知 + 未注册 reject、PluginSelector 整体 stub、RouteAdvancedMatch 真实挂载、`visible` watch 驱动回填）：

- **T1 高级匹配跨路由**：editingRoute=带 2 条 vars 的路由 → visible → 断言 2 条；visible=false → editingRoute=空 vars 路由 → visible → 切高级匹配 tab → 断言 **0 条**。
- **T2 插件组泄漏**：editingRoute=plugin_config_ids=['pg-1'] → visible → visible=false → editingRoute=null（新建）→ visible → 提交 → 断言 PUT/POST 载荷 `plugin_config_ids` 为 `[]`。
- 两条测试在修复前均为红（T1 断言 2 条残留、T2 断言残留的 ['pg-1']），修复后绿。
