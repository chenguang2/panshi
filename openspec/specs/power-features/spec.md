# power-features Specification

## Purpose

功能层增强契约：⌘K 命令面板动作层（集中注册表）、跨集群待发布聚合页（纯前端聚合）与长表单锚点 TOC。现代化战役批次③（frontend-power-features）建立；交付「高频操作一键可达、发布工作流一站审阅、长表单可导航」。

## Requirements

### Requirement: ⌘K 命令面板动作层

命令注册 SHALL 单点集中于 `utils/commandRegistry.ts`（id/title/keywords/section/run），业务页 SHALL NOT 自行散注册动作；GlobalSearch 面板 SHALL 分「页面 / 动作」双段渲染，键盘交互（↑↓ 跨段循环、Enter 执行、Ctrl+K 呼出/关闭）SHALL 保持既有行为不回退。

#### Scenario: 动作段渲染与执行

- **WHEN** 打开面板并过滤到动作条目（如「切换暗色」）
- **THEN** 动作段展示条目，Enter 执行 run() 并关闭面板

#### Scenario: 页面段既有行为不回退

- **WHEN** 过滤到导航条目并 Enter
- **THEN** 行为与升级前一致（router.push 跳转）

#### Scenario: 首批动作可用

- **WHEN** 打开面板
- **THEN** 至少含 暗色/亮色切换、待发布聚合页、跳集群子页（按集群名过滤）三类动作

### Requirement: 待发布聚合页

平台 SHALL 提供跨集群待发布聚合视图（路由 `/pending-changes`，复用 `clusters` 权限键，侧栏「核心功能」组可见）：集群分带 × 资源域分组行，pending 判定 SHALL 与各资源页 chips 同口径（updated_at > published_at）；行内 SHALL 桥接既有「差异预览」与「发布」编排；数据 SHALL 逐带懒加载（并发上限 4）且走共享分页拉取工具；聚合 SHALL 纯前端（后端零改动）。

#### Scenario: 带与行渲染

- **WHEN** 存在集群 A（2 域待发布）与集群 B（0 待发布）
- **THEN** A 带展开列 2 行（域 chip + 资源名 + 差异/发布动作），B 带折叠为「已全部发布」一行

#### Scenario: 懒加载与失败隔离

- **WHEN** 某域拉取失败
- **THEN** 该域行内显示「加载失败 · 重试」，不阻塞其他域与其他带

#### Scenario: 平台级空态

- **WHEN** 全平台无任何待发布
- **THEN** 页面渲染 EmptyState（图标 + 标题 + 说明），不渲染空带

#### Scenario: 侧栏与路由接线

- **WHEN** 持 clusters 权限的用户登录
- **THEN** 侧栏「核心功能」组出现待发布入口，路由可直达；无权限用户不可见不可达

### Requirement: 长表单锚点 TOC

平台 SHALL 提供共享 `FormToc.vue`（右侧 sticky 锚点导航 + scroll-spy 高亮 + 平滑滚动，reduced-motion 自动降级），挂载于 PluginEditorDrawer 表单模式的字段块（字段锚点 = `form-sec-<key>`）；显示阈值 SHALL 为条目数 ≥6 或表体滚动高 ≥2 屏。RouteFormModal SHALL NOT 挂载——其为 Tab 制（四 Tab 已是分组导航），逐 Tab 分组数低于阈值，按「阈值内不显示」如实排除（as-built 修正，2026-12-08 实施期盘点）。scroll-spy SHALL 在校验错误定位滚动后短暂让位（不与既有校验定位打架）。

#### Scenario: 阈值显示

- **WHEN** 表单字段数 ≥6（或表体 ≥2 屏）
- **THEN** 渲染右侧 TOC，随滚动高亮当前字段块

#### Scenario: 点击锚点

- **WHEN** 点击 TOC 条目
- **THEN** 平滑滚动至对应字段块（reduced-motion 环境直接跳转）

#### Scenario: 阈值内不显示

- **WHEN** 字段数 <6 且表体 <2 屏（如 RouteFormModal 各 Tab、短 schema 插件）
- **THEN** 不渲染 TOC（短表单零噪音；RouteFormModal 的 Tab 栏已承担分组导航）
