## Purpose

Theme system supporting multiple color presets, dark/light mode, and system preference detection.

## Requirements

### Requirement: Theme color presets

The system SHALL provide multiple preset theme colors that change the primary color of all UI components.

#### Scenario: Apply blue theme
- **WHEN** the user selects the blue theme preset
- **THEN** the primary color SHALL change to #1890ff
- **AND** all Ant Design components SHALL reflect the new primary color

#### Scenario: Apply green theme
- **WHEN** the user selects the green theme preset
- **THEN** the primary color SHALL change to #52c41a

#### Scenario: Apply purple theme
- **WHEN** the user selects the purple theme preset
- **THEN** the primary color SHALL change to #7c3aed

#### Scenario: Apply orange theme
- **WHEN** the user selects the orange theme preset
- **THEN** the primary color SHALL change to #fa8c16

#### Scenario: Theme persists after page reload
- **WHEN** the user selects a theme color
- **AND** the user refreshes the page
- **THEN** the selected theme SHALL still be applied

### Requirement: Dark mode toggle

<!-- 裁决来源：modernization-campaign D-1（2026-12-08 用户批准）——本期仅交付 token 层与
     antd darkAlgorithm 桥接（data-theme 属性驱动），不做可见切换入口与全页暗色验收；
     该需求原文（#141414/#f0f2f5 hex 形态）为旧模板时代漂移遗留，产品从未实现 UI 开关。
     场景标题为稳定标识符，保留原名、正文按新现实改写。 -->

The system SHALL provide a complete dark-theme OKLCH token value set under `[data-theme='dark']`, and the Ant Design theme bridge SHALL switch to `theme.darkAlgorithm` when the `data-theme` attribute is set to `dark`. 本期 SHALL NOT 提供暗色切换 UI 入口（下期批次交付可见切换与全页暗色验收）。

#### Scenario: Toggle to dark mode

- **WHEN** the root element's `data-theme` attribute is set to `dark`
- **THEN** the token layer SHALL resolve dark values（--bg 16% / --surface 21% / --fg 88% / --border 30% / --accent 提亮至 68% 明度，值表见 modernization-proposal-2026-12-08.md §2.1）
- **AND** Ant Design components SHALL use `theme.darkAlgorithm` tokens via the App.vue bridge

#### Scenario: Toggle to light mode

- **WHEN** the root element's `data-theme` attribute is removed or set to a non-`dark` value
- **THEN** the token layer SHALL resolve the existing light values（现值一律不变，31 页 parity 验收资产）
- **AND** the Ant Design bridge SHALL use the light algorithm

#### Scenario: System preference detection

- **WHEN** 宿主环境未设置 `data-theme` 属性（本期唯一受支持形态）
- **THEN** the token layer SHALL 默认亮色值集，不做 `prefers-color-scheme` 自动跟随（自动跟随与可见切换同为下期范围）

### Requirement: 排版音阶与中文字体回退

正文字号 SHALL 收敛为五档音阶 token 并全站归并：`--fs-label: 11px`（mono 标签/徽标/说明行）、`--fs-body: 12.5px`（正文/卡片行）、`--fs-table: 13px`（表格/工具条）、`--fs-title: 15px`（卡片标题/强调）、`--fs-head: 17px`（页头）；存量离散字号（9/10/10.5/11.5/12/14/16px 等 15 值）按映射归并，SHALL NOT 新增音阶外的正文字号值（22/36px 页型特例除外）。

`--font-body` / `--font-display` 字体栈 SHALL 显式包含中文回退（`'PingFang SC'`, `'Microsoft YaHei'`, `'Noto Sans CJK SC'`），跨平台中文渲染不再依赖系统默认兜底。

#### Scenario: 字号归并映射

- **WHEN** 检查 style.css 的 font-size 声明
- **THEN** 全部值 ∈ {11px, 12.5px, 13px, 15px, 17px} ∪ 页型特例 {22px, 36px}
- **AND** 无 10.5/11.5/12.5 以外的半像素值

#### Scenario: 中文字体回退生效

- **WHEN** 检查 theme.css 的 --font-body / --font-display 声明
- **THEN** 栈内显式包含 PingFang SC、Microsoft YaHei、Noto Sans CJK SC

### Requirement: 动效分级 token

过渡时长 SHALL 收敛为三档 token（`--dur-fast: 150ms` / `--dur-base: 200ms` / `--dur-slow: 300ms`）+ 统一缓动 `--ease`；style.css SHALL 提供 `prefers-reduced-motion: reduce` 兜底（非必要过渡降为 0.01ms）。

#### Scenario: reduced-motion 兜底

- **WHEN** 系统声明减少动态效果偏好
- **THEN** 装饰性过渡时长降至近零，交互状态切换仍即时可辨

### Requirement: z-index token 阶梯

浮层层级四档 SHALL token 化（`--z-modal: 1000` / `--z-antd-float: 2000` / `--z-antd-popup: 2100` / `--z-toast: 3000`），style.css 层级阶梯规则改挂变量，**数值与决胜语义不变**（#94 阶梯块语义原样保留，仅值来源改为 token）。

#### Scenario: 阶梯数值不变

- **WHEN** 检查 style.css 层级阶梯块
- **THEN** 四档生效数值仍为 1000/2000/2100/3000，以 var(--z-*) 形式表达

### Requirement: Theme persistence

Theme preferences SHALL be persisted across sessions.

#### Scenario: Theme saved to localStorage
- **WHEN** the user changes any theme setting
- **THEN** the preference SHALL be saved to localStorage

#### Scenario: Theme restored on login
- **WHEN** the user logs in and the app loads
- **THEN** the theme preference SHALL be restored from localStorage
- **AND** applied before rendering to avoid flash
