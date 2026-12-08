# feedback-components Specification

## Purpose

反馈层组件契约：空态三件套（EmptyState）、骨架屏组件族（TableSkeleton / CardGridSkeleton / StatSkeleton）与全局键盘焦点环。现代化战役批次②（frontend-feedback-components）建立；交付「加载有骨架、空态有出口、键盘有焦点」的基线体验。

## Requirements

### Requirement: EmptyState 空态三件套

平台 SHALL 提供 `components/EmptyState.vue` 作为列表/卡片空态的唯一组件形态：图标（StrokeIcon 语义名）+ 标题 + 可选描述 + 可选 CTA 按钮；CTA 点击 SHALL 发出 `action` 事件由宿主页决定行为。a-table 空态 SHALL 经 `#emptyText` 槽消费该组件（槽名契约不变，#57）。

组件解剖 SHALL 复用设计原语 `.empty5`（`src/style.css` 唯一数值实现，proposal-c theme.css 同源）；动作区 SHALL 以 default 插槽为入口（多按钮双形态宿主沿用），`ctaText` + `ctaVariant` SHALL 提供单按钮便捷形态；`#icon` 具名槽 SHALL 支持自定义图标宿主；容器 SHALL 带 `role="status"` 供读屏播报。该组件 SHALL 为批次②前既有 EmptyState（central-management-parity 批次 C）的超集，旧消费方（NotFoundView / ClickHouseConfig）契约不变。

#### Scenario: 完整三件套渲染

- **WHEN** 传入 icon/title/description/cta-text 且监听 action
- **THEN** 四要素依序渲染，CTA 点击触发一次 action 事件

#### Scenario: 最小形态

- **WHEN** 只传 title
- **THEN** 仅渲染图标与标题，不渲染描述与 CTA 占位

#### Scenario: 旧消费方契约不变

- **WHEN** 既有消费方（NotFoundView / ClickHouseConfig）按 title/description/icon + default 插槽使用
- **THEN** 渲染与扩展前一致（超集兼容，无回归）

#### Scenario: 暗色跟随

- **WHEN** 根元素挂 data-theme="dark"
- **THEN** 空态前景/边框色走暗色 token 值集，无硬编码色值（#101）

### Requirement: 骨架屏组件族

平台 SHALL 提供 `TableSkeleton` / `CardGridSkeleton` / `StatSkeleton` 三个骨架组件：pulse 动画 SHALL 挂 1.6s 环境节奏（非交互过渡三档）且在 `prefers-reduced-motion: reduce` 下降级为静态底色；骨架占位底色 SHALL 用 `--muted` 低透明度（禁硬编码 hex）。

#### Scenario: 表格骨架几何

- **WHEN** TableSkeleton 以默认行数渲染
- **THEN** 产出表头条 + 行条占位，行高与表格行高一致（±2px）

#### Scenario: reduced-motion 降级

- **WHEN** 系统声明 prefers-reduced-motion: reduce
- **THEN** pulse 动画停止，占位保持静态可见

#### Scenario: 首次加载触发契约

- **WHEN** 列表页处于「数据为空且首次 loading」状态
- **THEN** 渲染骨架替换空表格；翻页/筛选/刷新（已有数据）不得替换已渲染表格

### Requirement: 全局焦点环

style.css SHALL 提供全局 `:focus-visible` 焦点环（2px `var(--accent)` outline + offset），交互类按钮/链接统一生效；SHALL NOT 对 antd 已有焦点样式的组件叠加双环（真机实测 antd 自带 2px accent 同色环，无需豁免）；焦点环不进入 hover/active 态。

#### Scenario: 键盘焦点可见

- **WHEN** 用户以 Tab 键聚焦 .btn / .link-btn / .op-pub / .n-act / .mi 等自绘交互类
- **THEN** 出现 accent 色 2px 焦点环

#### Scenario: 鼠标点击无环

- **WHEN** 用户以鼠标点击同一控件
- **THEN** 不出现焦点环（:focus-visible 不命中）

#### Scenario: 守卫双向验证

- **WHEN** 源码守卫检查全局规则存在性
- **THEN** 规则缺失转红；破坏 var 引用转红；复原后复绿
