# Proposal

## Why

全站 **41 个**手写 `.modal-overlay` 弹窗壳（`components/` 27 + `views/` 14）里，只有 `GlobalSearch.vue` 处理了 Esc；其余：

- **键盘关不掉**（表单填到一半必须去点 × 或取消）；
- 没有 `role="dialog"` / `aria-modal`（读屏软件不知道这是对话框）；
- 打开后**焦点仍停在触发按钮**上（键盘用户 Tab 会走到底层页面）。

用户 2026-12-03 裁决按方案 A 治理：抽 composable，分两批落地。

## What Changes

- 新增 `composables/useModalA11y.ts`：
  - **只关最上层**（模块级打开栈，后进先出），嵌套弹窗（表单里再开选择器）一次只关一层；
  - **复用各弹窗自己的关闭函数**（调用方传 `onClose`，通常就是 `×` 按钮的 handler）——因此"有未保存内容先确认"的语义零改动；
  - 打开时焦点移入弹窗（`dialogEl` + `tabindex="-1"`），关闭时还原到打开前的元素；
  - 卸载时出栈并移除监听（避免 Esc 被已销毁弹窗占位）。
- **批次 1（本次）**：10 个表单/抽屉组件接入（各 1 行调用 + 模板 4 个属性）：
  `NodeFormModal`、`ClusterFormModal`、`DnsQueryFormModal`、`PluginEntityFormModal`、`RouteFormModal`、`SslFormDrawer`、`SslGenerateDialog`、`StaticResourceFormModal`、`StreamProxyFormWizard`、`UpstreamFormModal`；
- **批次 2（后续）**：其余 31 个弹窗（只读/查看类、确认类、视图内联弹窗）按同一模式接入。

## Capabilities

### New Capabilities

（无——`skip_specs: true`；属交互可访问性改进，无 spec 级需求变化）

### Modified Capabilities

（无）

## Impact

- 前端：新增 1 个 composable + 1 个测试文件；批次 1 改 10 个组件（模板属性 + script 3 行）。
- 既有组件测试零改动即通过（219 passed），因为 Esc/焦点属新增能力，不影响原有断言。
- 真机：节点「添加节点」与「添加上游」弹窗 Esc 均可关闭；`role/aria-modal/tabindex` 就位；打开后焦点在弹窗内。
- 不做：不抽 `<ModalShell>` 组件（会改 41 个壳的 DOM 结构与样式，视觉回归面大，且与 AGENTS #25 的手写壳约定冲突）。
