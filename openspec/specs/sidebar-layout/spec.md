## Purpose

Left-side vertical navigation bar for authenticated layout, replacing the top horizontal menu.

## Requirements

### Requirement: Sidebar navigation layout

The system SHALL provide a left-side vertical navigation bar with collapsible sections (分组) for the authenticated layout. Section and item visibility SHALL be filtered by feature flags and user permissions; the active route's section SHALL always be expanded.

#### Scenario: Sidebar displays navigation items
- **WHEN** the user loads any page under the authenticated layout
- **THEN** the sidebar SHALL display the following sections and navigation items (feature/permission filtered):
  - **核心功能**: 概览, 集群管理, 节点管理, 上游管理, 路由管理, 插件组, 插件元数据, 全局规则, 静态资源
  - **证书管理** (positioned after 核心功能): CA 根证书 (`/ssl/ca`), 服务器证书 (`/ssl/server`) — both gated by the `ssl_cert` feature and `ssl_cert` permission
  - **边缘网络**: edge.env 配置, 四层代理, DNS代理[UDP], DNS代理[HTTP]
  - **综合**: 统一管理, 指标查询, 指标总览 (metrics feature)
  - **系统管理**: 插件开关, 数据库管理, 数据迁移, 备份与容灾, 审计日志, ClickHouse 配置, 中继区域管理, 用户管理 (feature/permission/adminOnly gated)
  - **运维管理**: Edge直连, 数据导入, 工具箱, 自启动管理, Ansible 主机清单, 节点任务
- **AND** the current active page SHALL be highlighted in the sidebar
- **AND** sections with zero visible items SHALL NOT render

#### Scenario: Section collapse/expand
- **WHEN** the user clicks a section title
- **THEN** that section's items SHALL collapse or expand
- **AND** the expanded/collapsed state SHALL persist across page navigation
- **WHEN** the active route belongs to a collapsed section
- **THEN** that section SHALL auto-expand so the highlighted item stays visible

#### Scenario: Sidebar collapse/expand
- **WHEN** the user clicks the sidebar collapse trigger
- **THEN** the sidebar SHALL collapse to a narrow icon-only mode
- **AND** text labels (section titles, item labels) SHALL be hidden
- **AND** the collapsed/expanded state SHALL persist across page navigation

#### Scenario: Sidebar dark theme
- **WHEN** the sidebar is rendered
- **THEN** it SHALL follow the global theme variables (surface background in light theme) instead of the historical hardcoded `#001529`

#### Scenario: Sidebar logo
- **WHEN** the sidebar is rendered
- **THEN** the "磐石 Admin" logo (icon + name + version) SHALL be displayed at the top

### Requirement: Navigation menu reflects permissions

The sidebar navigation SHALL respect user permissions and role.

#### Scenario: Admin sees system management
- **WHEN** the current user has role "admin"
- **THEN** the sidebar SHALL display "系统管理" section containing "用户管理"

#### Scenario: Non-admin hides system management
- **WHEN** the current user has role other than "admin"
- **THEN** the sidebar SHALL NOT display "系统管理" or "用户管理"

#### Scenario: Permission-based menu items
- **WHEN** the user lacks "edge_nodes" permission
- **THEN** the "边缘节点" navigation item SHALL be hidden

### Requirement: 侧边栏激活项由路径推导

侧边栏菜单项的激活态 SHALL 由当前路由路径与菜单项自身路径的**最长前缀匹配**推导：`/` 仅在路径恰为 `/` 时命中；其余菜单项在 `当前路径 === 菜单项路径` 或 `当前路径以「菜单项路径 + /」开头` 时命中，多候选取最长者。激活判定 SHALL NOT 依赖手工维护的路由名清单（逐页 `if (item.route === …) return name === '…'` 一类枚举）。

每个菜单项 SHALL 在自身路径下被判为激活；同一路径下 SHALL 有且仅有一个菜单项处于激活态。参数化详情页（如 `/node-tasks/:id`）SHALL 让所属列表项保持激活。

#### Scenario: 四个曾漏登记的页面正确高亮

- **WHEN** 用户点击侧边栏「节点管理」(`/nodes`)、「ClickHouse 配置」(`/clickhouse-config`)、「中继区域管理」(`/relay-gateways`)、「审计日志」(`/audit-log`) 并从对应路径渲染页面
- **THEN** 该菜单项 SHALL 显示为激活态（`.nav-item.active`），且侧边栏处于激活态的菜单项数量恰为 1

#### Scenario: 详情页沿用列表项激活

- **WHEN** 用户停留在节点任务详情页 `/node-tasks/{id}`
- **THEN** 侧边栏「节点任务」SHALL 保持激活态

#### Scenario: 前缀相近的页面互不抢激活

- **WHEN** 用户停留 `/metrics/dashboard`
- **THEN** 仅「指标总览」激活，「指标查询」(`/metrics`) SHALL NOT 同时激活
- **WHEN** 用户停留 `/metrics`
- **THEN** 仅「指标查询」激活

#### Scenario: 活动分组自动展开

- **WHEN** 用户把所有分组收起后，直接访问上述任一页面（含整页深链）
- **THEN** 该页面所在分组 SHALL 自动展开，激活项可见

#### Scenario: 新增菜单项零登记即生效

- **WHEN** 开发者向侧边栏新增菜单项（`route` 指向已注册路由）
- **THEN** 该项在其路径下 SHALL 自动获得激活态，无需改动激活判定代码
- **THEN** 源码守卫 SHALL 对全部菜单项断言「在该路径下解析出的激活项恰为自身」
