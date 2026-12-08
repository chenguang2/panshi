# Proposal: frontend-feedback-components（批次②）

## Why

现代化差距分析（docs/refactoring/modernization-gaps-2026-12-08.md）★★ 梯队三项反馈层缺口：

- **G7 骨架屏 0 处**：全站加载态只有 Spin 转圈，首屏出现「先空白 → 突然弹出全表」的跳变（调研共性趋势③：交互密度 ≠ 视觉密度——加载期也应保持布局密度）；
- **G9 空态零组件化**：a-table 空态用 antd 默认插画（与平台自绘语言不符）或纯文字「暂无数据」，无行动出口；批准示例页（modernization-pending-changes.html relay-test 带）已演示 EmptyState 三件套形态；
- **G8 焦点可见性薄弱**：`focus-visible` 仅 3 处命中，键盘导航（Tab）几乎不可见焦点环；纯键盘运维操作无法定位当前控件。

## What Changes

1. **EmptyState.vue 共享组件**（G9）：图标 + 标题 + 描述 + CTA 按钮三件套，`#emptyText` 槽消费契约不变；暗色 token 自动跟随。
2. **骨架屏组件族**（G7）：`TableSkeleton`（表格行×列占位）+ `CardGridSkeleton`（卡片网格占位）+ `StatSkeleton`（指标卡占位）；pulse 动画挂 `--dur-*` token，`prefers-reduced-motion` 自动降级为静态灰块。
3. **焦点环全局化**（G8）：style.css 全局 `:focus-visible` accent 环（`var(--accent)` 2px + offset），交互类（.btn/.link-btn/.op-pub/.n-act/.mi 等）统一；不与 antd 自带 focus 态双环叠加。
4. **试点接线**（逐页回归，不一次性全站）：表格骨架 = RouteList / UpstreamList / NodeList 三列表页；卡片骨架 = StreamProxyList（卡片页代表）；EmptyState = 上述四页 + Dashboard 统计空档；焦点环为全局规则零接线。

## 决策记录

- D-1（本变更）：骨架动画形态 = **pulse（透明度呼吸）**而非 shimmer 横扫——reduced-motion 降级更自然（静态灰块）、无横向位移引起的布局感知问题、实现只依赖既有 `--dur-*` token。
- D-2（本变更）：骨架触发时机 = **首次加载**（数据为空且 loading 中）；翻页/筛选/刷新保持表格 + 既有 Spin 行为，避免已渲染布局被骨架替换造成闪烁。
- D-3（本变更）：焦点环只在 `:focus-visible`（键盘焦点）出现，鼠标点击不出现环；antd 组件若已有焦点样式，以 antd 为准不加双环（实现时逐类核对）。

## Capabilities

### 修改

- `feedback-components`（新能力）：EmptyState / 骨架族 / 焦点环的组件契约与接线规范。

## Impact

- 新组件 3 个 + 守卫 2 个；style.css 全局规则 1 块；试点页 4 个接线；无后端、无 API、无 schema 变更。
- 风险：骨架/空态为纯新增形态（零既有行为替换）；焦点环全局规则需逐类核对 antd 双环；接线页逐页真机回归。
