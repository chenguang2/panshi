# Proposal

## Why

审计日志页（AuditLog.vue）是控制台语言改造（proposal-c 列表页批次）最后一个未对齐的系统管理列表页。用户已批准设计稿 `docs/ui/Live-Artifact-5/proposal-c/audit-logs.html`（真实数据 1:1、可交互），本轮按设计稿改造真实页，向节点管理全面对齐（mockup-parity-standard 列表页解剖）。

现状差集：工具条为 4 个 a-select（130/150/200/140）+ 搜索 200 + 日期 240 的旧 filter-bar，无状态 chips 行、无列配置、无页头徽标；表格为 a-table 裸解剖（非 grid-table）；分页为 antd 内置（视觉未对齐 chips/分页条规范）。

## What Changes

- **工具条对齐 nodes 口径**（TableToolbar 共享件）：搜索 150 → 用户 104 → 资源 120 → IP 104 → 时间范围 240（audit 特有维度保留）→ spacer → 刷新 → 列配置 popover；「全部操作」下拉退役，动词维度改由 chips 行承担（filter-architecture #85）。总数不再出现在工具条（#86：chips「全部 N」+ 分页条两处）。
- **操作 chips 行**（新增）：`操作` 标签 + 七枚大类 chips（全部/更新/创建/删除/发布/凭据查看/其他），计数为**后端聚合权威值**（#85-④），点击即按大类筛选并重取列表。
- **后端聚合与筛选**：新增 `GET /system/operations/action-counts`（与列表同口径过滤、不含 category 本身；GROUP BY action 后按动词后缀归大类：update→更新、create/batch_create→创建、delete/batch_delete/history_delete/cleanup→删除、publish/rollback→发布、view_credential/*_credential→凭据查看、其余→其他）；`GET /operations` 增 `category` 筛选参数（SQL LIKE 后缀匹配，SQLite/PG 双方言安全）。端点挂 `require_permission('audit_logs')` + feature 门控，补 `test_security_guard` 匿名采样（约定 #19）。
- **表格 grid-table 解剖**：`grid-table` 类 + 列宽自适应（useFitColumnWidths：设计宽 #34/165/90/160/150/325/130，min-width 1054，detail 弹性列吸收余量）+ 表头拖宽/拖序（useColumnDragColumns）+ 列显隐个性化（ColumnConfigPopover + useColumnConfig，存储键 `audit_log_standalone`；序号列恒展示不进勾选）。操作三色调标签（创建/上传/导入/生成=success、删除/清理/归档=danger、其余=neutral）、时间/IP mono、默认模板详情显示「—」全部保留。
- **页头徽标**（#92 补充维度）：`<PageStatBadges>`——首枚 accent「N 资源类型」（meta.resources 数）、次枚「最早 YYYY/MM/DD」（meta.oldest）；不重复 chips「全部 N」。
- **归档提示**：「记录量较大，建议归档历史数据」迁到 chips 行右端（meta 达阈值时出现），归档历史/归档清理入口与浮层行为零变化。
- **零行为变更**：筛选语义（user/resource/ip/keyword/时间范围）、导出 CSV/Excel、归档流、详情抽屉（480 右侧 + 复制）、行点击开抽屉、资源跳转映射全部保留；审计日志不在统一管理面板（无 scoped 形态）。

## Capabilities

### Modified Capabilities

- `audit-log-ui`：ADDED requirement「列表页控制台解剖」——工具条/chips/表格解剖/列配置/页头徽标向节点管理列表页标准对齐；chips 计数 SHALL 为后端权威聚合。

## Impact

- `backend/app/api/v1/system.py`：action-counts 端点 + /operations category 参数 + 大类归类规则。
- `backend/tests/test_audit_operations_api.py`：归大类与 category 筛选用例（先 RED）；`backend/tests/test_security_guard.py` 补匿名采样。
- `frontend/src/views/AuditLog.vue`：工具条/chips/表格解剖/列配置/页头徽标改造。
- `frontend/src/components/ColumnConfigPopover.vue`：`all-actions` 为空时隐藏「操作按钮」段（审计无行内动作；既有消费方传非空数组不受影响）。
- `frontend/src/api/auditLog.ts`：action-counts 客户端 + AuditLogQuery 增 category。
- 验证：`pytest test_audit_operations_api.py` + 安全守卫 + `vitest` AuditLog 相关 + `vue-tsc -b` + 真机 Playwright 截图对照设计稿。
