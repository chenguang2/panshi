# Audit Log Ui

## Purpose

审计日志查看界面规范：管理员/授权用户可查看分页审计列表，支持动态筛选、详情抽屉（滚动/复制）、资源链接跳转与 CSV/Excel 导出。

## Requirements

### Requirement: Audit log list page accessible to admin only
The system SHALL provide a page at `/audit-log` under "系统管理" menu, visible only to users with `permission: system_audit` and `feature: audit_log`. When `feature: audit_log=false`, the module is completely hidden even for admin (feature flag highest priority).

#### Scenario: Admin user sees menu item when feature enabled
- **WHEN** admin (role=admin) loads sidebar and `features.yaml` has `audit_log: true`
- **THEN** "审计日志" appears under "系统管理" group

#### Scenario: Admin does not see menu item when feature disabled
- **WHEN** admin loads sidebar and `features.yaml` has `audit_log: false`
- **THEN** "审计日志" is hidden (feature flag highest priority)

#### Scenario: Non-admin user does not see menu item
- **WHEN** regular user (role=user) loads sidebar
- **THEN** "审计日志" is hidden

### Requirement: Audit log list displays paginated table with columns
The list page SHALL display a table with columns: 时间、用户、资源、操作、详情、IP（列序 = 自然语序「何时·谁·对哪个资源·做了什么」，2026-10-29 验收调整）。资源列 SHALL 以「{资源中文名} #{resource_id}」合并展示（resource_id 为空仅显示资源名）；不再单列资源ID。操作列 SHALL 按动作语义着色：删除/批量删除/清理类显示 danger 弱色标签，创建/导入/生成类显示 success 弱色标签，其余显示中性描边标签；标签文案 SHALL 仅含动词中文名（资源名由资源列承载，避免整列重复；tooltip 显示全称+原始 action）。列表排序 SHALL 唯一为时间倒序（后端 `id desc`），表头不提供列排序控件。筛选条右侧统计文案 SHALL 为「筛选结果 X 条 · 全库共 Y 条（最早 …）」形态，X 为当前筛选结果数、Y 为库内累计数。

#### Scenario: Page loads and shows audit logs
- **WHEN** admin visits `/audit-log`
- **THEN** table shows latest 20 entries (default page size), descending by `created_at`
- **THEN** each row shows: formatted timestamp, username, color-coded action tag, resource with merged `#resource_id`, truncated detail (max 50 chars + tooltip, default-template detail shows "—"), ip_address
- **THEN** the counter line reads 「筛选结果 20 条 · 全库共 {Y} 条（最早 {date}）」 matching response totals

#### Scenario: Pagination works
- **WHEN** admin clicks page 2
- **THEN** table shows entries 21-40

#### Scenario: Default time range is last 7 days
- **WHEN** admin first visits `/audit-log`
- **THEN** time range filter defaults to "最近 7 天" and the list reflects that range

#### Scenario: Combined filters
- **WHEN** multiple filters applied
- **THEN** results satisfy ALL filters (AND logic)

#### Scenario: Delete-family actions are visually distinct
- **WHEN** a row's action verb is delete/batch_delete/cleanup family
- **THEN** the action tag renders in the danger tone; create/import/generate family renders success tone; other verbs render neutral outline

### Requirement: Dynamic filter options from API
The filter dropdowns (用户、资源、操作、IP) SHALL load options dynamically from backend API `/api/v1/system/operations/meta` returning distinct values, not hardcoded. Dropdowns SHALL be searchable (type-to-filter) via a-select showSearch. The meta response SHALL include `ips` (distinct non-empty ip_address values) alongside users/actions/resources. The 操作 dropdown SHALL be linked to the 资源 selection: when a resource is chosen, only actions whose `resource_verb` resource segment matches it are offered (2026-10-29 用户验收反馈)；actions whose resource segment cannot be resolved appear only under 全部资源. Switching 资源 SHALL clear a selected 操作 that no longer matches.

#### Scenario: Filter options loaded dynamically
- **WHEN** admin opens `/audit-log` page
- **THEN** frontend calls `GET /api/v1/system/operations/meta`
- **THEN** response provides `{users: [...], actions: [...], resources: [...], ips: [...]}`
- **THEN** dropdowns populated with returned values, each selectable by typing to search

#### Scenario: Action options follow the selected resource
- **WHEN** admin selects 资源 = ClickHouse 配置
- **THEN** the 操作 dropdown offers only clickhouse_config_* actions (plus 全部操作)
- **THEN** the list reloads filtered by the resource
- **WHEN** a previously selected action no longer matches the newly chosen resource
- **THEN** the action selection is cleared automatically

### Requirement: Detail drawer with scroll and copy support
The detail drawer SHALL support vertical scrolling for long `detail` content, and provide a "复制" button to copy full detail to clipboard.

#### Scenario: Long detail content scrollable
- **WHEN** drawer opens with detail exceeding drawer height
- **THEN** drawer content area is scrollable (max-height with overflow-y: auto)

#### Scenario: Copy detail to clipboard
- **WHEN** admin clicks "复制" button in drawer
- **THEN** full `detail` text copied to clipboard, toast shows "已复制"

### Requirement: Resource link navigation via maintainable mapping
The list page 资源列 SHALL render resource names as clickable links to corresponding detail pages when a mapping exists, navigating via in-app router (no full page reload). The resource-to-route mapping SHALL be maintained in a single config file (`frontend/src/config/auditResourceRoutes.ts`) for easy maintenance. Resources without a mapping SHALL render as plain text with the raw resource key as tooltip.

#### Scenario: Click cluster name navigates to cluster detail
- **WHEN** the list shows `resource="cluster"`, `resource_id=1`
  <!-- 2026-10-29 UX review 裁决：原 spec 的 `<a href="/clusters/1">` + window.location.href 整页刷新改为 SPA 内 router 导航；场景标题保留 -->
- **THEN** the resource cell renders as a link to `/clusters/1`
- **WHEN** clicked, navigates via router to cluster detail page without full page reload

#### Scenario: New resource type added without code changes to drawer
- **WHEN** new resource type "plugin_config" added to `auditResourceRoutes.ts`
- **THEN** the resource cell automatically renders link for plugin_config resources

#### Scenario: High-frequency resources are navigable
- **WHEN** the list shows resources upstream / route / user / ssl_cert / node_task / autostart with a resource_id
  <!-- 2026-10-29 落地微调：node 无独立页面（节点列表仅存在于集群子页），以 autostart（/edge-autostart）替代——proposal 影响节已预告按路由存在性校准 -->
- **THEN** each renders as a link to its list page per the mapping table

#### Scenario: Non-mapped resources render as plain text
- **WHEN** the list shows a resource with no route mapping (e.g. `db_migration`)
- **THEN** the cell renders plain text (Chinese label) with the raw resource key as tooltip, not a link

### Requirement: Export to CSV/Excel with large dataset support
The page SHALL provide "导出 CSV" / "导出 Excel" buttons exporting the current filtered result set. Export SHALL always be generated by the backend (`POST /api/v1/system/operations/export`) regardless of dataset size; the frontend per-page streaming path SHALL be removed. When the filtered count exceeds the backend export cap (50000), the UI SHALL warn 「筛选结果超过 50000 条，仅导出最近 50000 条」 before download. Exported cell values SHALL be neutralized against spreadsheet formula injection: a value whose first character is one of `=`, `+`, `-`, `@` (or a tab/CR) SHALL receive a leading single-quote prefix before being written, for both CSV and XLSX exports.

#### Scenario: Export current filtered results (small dataset)
- **WHEN** admin clicks "导出 CSV" and filtered count ≤ 5000
- **THEN** frontend calls `POST /api/v1/system/operations/export` with current filters
- **THEN** downloads the generated file via the existing task download endpoint
  <!-- 2026-10-29 UX review 裁决：≤5000 前端逐页拉全量（最多 25 次串行请求）路径移除，统一走后端生成；行为不变、路径收敛 -->

#### Scenario: Export large dataset (async backend generation)
- **WHEN** admin clicks "导出 CSV" and filtered count > 5000
- **THEN** frontend calls `POST /api/v1/system/operations/export` with filters
- **THEN** backend returns `{task_id: "..."}`, polls `/api/v1/system/operations/export/{task_id}` until `status="ready"`
- **THEN** downloads file via `GET /api/v1/system/operations/export/{task_id}/download`

#### Scenario: Export truncation warning
- **WHEN** admin exports and the filtered count exceeds 50000
- **THEN** a warning 「筛选结果超过 50000 条，仅导出最近 50000 条」 is shown before/with the download

#### Scenario: Export Excel
- **WHEN** admin clicks "导出 Excel"
- **THEN** downloads .xlsx with proper column widths and headers (same async logic for large datasets)

#### Scenario: Export neutralizes formula injection
- **WHEN** an exported cell value (e.g. a description field) begins with `=`, `+`, `-` or `@`
- **THEN** the cell SHALL be written with a leading single-quote prefix so spreadsheets treat it as text
- **AND** the neutralization SHALL apply to both CSV and XLSX exports, verified by export round-trip tests

### Requirement: Time range quick presets
The time range filter SHALL provide quick presets: 今天、近 7 天、近 30 天。Clicking a preset SHALL apply the corresponding range and reload page 1. Clearing the range SHALL remove the time constraint and reload.

#### Scenario: Preset applies range
- **WHEN** admin clicks "近 30 天" preset
- **THEN** the range picker shows the last 30 days and the list reloads from page 1 with that range

#### Scenario: Clearing range removes time constraint
- **WHEN** admin clears the range picker
- **THEN** the list reloads without start/end constraints

### Requirement: Archive history access
The page SHALL provide an 「归档历史」 entry listing server-side archive files (`data/archives/`): filename, size, archive time, each with a download action (authorized blob download). The backend SHALL expose `GET /api/v1/system/operations/archives` (list) and `GET /api/v1/system/operations/archives/{filename}/download`, both gated by `audit_logs` permission and the `audit_log` feature flag. The archive listing SHALL be included in the security guard unauthenticated samples.

#### Scenario: Admin lists past archives
- **WHEN** admin opens 「归档历史」
- **THEN** a list shows each archive file with filename/size/time and a 下载 button

#### Scenario: Admin downloads a past archive
- **WHEN** admin clicks 下载 on an archive row
- **THEN** the CSV file downloads with Authorization header (blob), no top-level navigation

#### Scenario: No archives yet
- **WHEN** the archive directory is empty
- **THEN** the list shows empty state 「暂无归档存档」 with hint text pointing to 归档清理

### Requirement: Keyword search over audit details
The list endpoint SHALL accept a `keyword` parameter matching `detail` (case-insensitive substring) or exact `resource_id`; the filter bar SHALL provide a search input with placeholder 「搜索详情 / 资源ID」. Search SHALL combine with existing filters (AND) and reset to page 1 on enter/apply.

#### Scenario: Keyword matches detail content
- **WHEN** admin enters 「默认连接」 in the search box and presses Enter
- **THEN** the list shows only rows whose detail contains that substring (case-insensitive)

#### Scenario: Keyword matches resource id
- **WHEN** admin enters a pure number 「8」
- **THEN** rows with resource_id=8 are included in results alongside detail substring matches

### Requirement: 列表页控制台解剖

审计日志列表页 SHALL 采用控制台列表页标准解剖（mockup-parity-standard，对齐节点管理）：第一行工具条（搜索 150 / 用户 104 / 资源 120 / IP 104 / 时间范围 240 / 刷新 / 列配置），第二行「操作」chips 行（动词大类 + 权威计数，点击即筛），grid-table 表格解剖（序号列恒展示、mono 时间/IP、三色调操作标签、默认模板详情显示「—」），页头徽标为补充维度（资源类型数 + 全库最早记录时间）。工具条 SHALL NOT 重复展示总条数（总数只由 chips「全部 N」与分页条承担）。

- 操作大类计数 SHALL 来自后端聚合端点（与列表业务筛选同口径、不含操作大类自身），SHALL NOT 用分页抽样估算全量。
- 动词大类归类 SHALL 为稳定规则：update→更新；create/batch_create→创建；delete/batch_delete/history_delete/cleanup→删除；publish/rollback→发布；view_credential 与 *_credential→凭据查看；其余→其他。
- 列配置 SHALL 支持显隐勾选与列宽/列序个性化（序号列恒展示、不进勾选），配置持久化且与独立页键分立。
- 「记录量较大，建议归档历史数据」提示 SHALL 保留（达阈值出现在 chips 行右端）。

#### Scenario: 操作 chips 权威计数与筛选

- **WHEN** 用户进入审计日志页并点击「删除」chips
- **THEN** chips 计数来自 action-counts 聚合端点（全库口径），列表请求携带 category=delete 且仅返回删除类操作

#### Scenario: 列配置个性化

- **WHEN** 用户在列配置弹窗取消勾选「IP」并拖宽「详情」列
- **THEN** 表格即时隐藏 IP 列、详情列宽生效；刷新页面后配置保留（audit_log_standalone 存储键）

#### Scenario: 既有能力零回退

- **WHEN** 用户使用关键字/时间范围/用户/资源/IP 筛选、导出 CSV/Excel、执行归档清理、点击行查看详情抽屉
- **THEN** 行为与改造前一致
