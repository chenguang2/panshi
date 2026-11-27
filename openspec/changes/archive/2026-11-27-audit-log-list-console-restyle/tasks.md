# Tasks

## 1. RED：后端失败测试先行

- [x] 1.1 `test_audit_operations_api.py` 新增 3 例：action-counts 七类归类（含 archive→其他、batch_create→创建 钉点）+ 同口径过滤 + category 筛选六类参数化；先 3 failed 确认 RED
- [x] 1.2 `test_security_guard.py` UNAUTHENTICATED_SAMPLES 补 `("get", "/api/v1/system/operations/action-counts")`

## 2. 后端实现（GREEN）

- [x] 2.1 `system.py`：`_action_category()` 归类 + `_category_condition()`（LIKE 后缀 ESCAPE，双方言安全；other=否定具名类并集）+ `GET /operations/action-counts` + `/operations` 增 `category` + `/operations/export` 增 category（导出与 chips 同口径）
- [x] 2.2 两文件 **136 passed** 转绿

## 3. 前端

- [x] 3.1 `api/auditLog.ts`：`getAuditLogActionCounts()` + AuditLogQuery/export 增 `category`
- [x] 3.2 `ColumnConfigPopover.vue`：`allActions` 为空时隐藏「操作按钮」段（消费方回归 90 passed）
- [x] 3.3 `AuditLog.vue` 改造：TableToolbar 工具条 + 操作 chips 行（归档提示右置）+ grid-table 表格（fit widths/drag columns/列配置键 `audit_log_standalone`）+ PageStatBadges 徽标；a-select 四枚退役；「全部操作」下拉 → chips
- [x] 3.4 源码守卫：mockupParity 增「审计日志」段 5 例（au-①…au-⑤）
- [x] 3.5 既有断言反转：统计行退役→页头徽标用例、a-select 下拉用例→原生 l5-select、操作下拉联动段→资源/chips 正交段；AuditLog 23 + mockupParity 157 + NodeList 等 90 全绿；`vue-tsc -b` 0 错
- [x] 3.6 附带：`auditResourceRoutes.ts` 补录 `db_backup_test_target`/`db_backup_update_target` legacy 标签（刷屏「未识别」消除）；资源列 `#id` 前置空格；设计页 `#` 列宽 34→45（对齐 table-anatomy 全站标准）

## 4. 真机验证与收口

- [x] 4.1 Playwright 真机（1600×1000，dev 前端）：页头徽标（25 资源类型/最早 2026/10/29）✓；工具条口径 ✓；chips 七枚计数随默认近 7 天筛选联动（全部 169/更新 11/创建 60/删除 57/发布 0/凭据查看 0/其他 41）✓；点击「删除」→ 列表 57 条（category 参数生效）✓；行点击 → 详情抽屉 ✓；无横向溢出 ✓；截图 `/tmp/opencode/audit-real-final.png`
- [x] 4.2 `openspec validate --all` 220 passed / 0 failed

## 5. 用户实测回归修复（2026-11-27 下午）

- [x] 5.1 RED：mockupParity 增 au-⑥（顺序宇宙含 index + resolveOrderedColumns 单点）/ au-⑦（外置 ListPager + :pagination="false"）两守卫，先失败
- [x] 5.2 修复①列无法拖动：根因 = `ALL_COLUMN_KEYS` 手写六键（不含 index）→ 拖拽传入的全量序被 `setColumnOrder` 按 6 键宇宙清洗、固定列 index 被丢弃并补位到末尾（Playwright 存储序取证实锤）。修复 = `ALL_COLUMN_KEYS` 由 `columns.map` 派生（含 index，同 NodeList/RouteList 模式）+ 顺序重建改共享 `resolveOrderedColumns` 单点（#79）
- [x] 5.3 修复②分页行不一致：a-table 内置分页 → 外置 `ListPager`（`:pagination="false"`，与节点管理同款页码行；审计无分组维度，纯视觉/交互对齐，分页参数仍服务端）
- [x] 5.4 真机复验：拖「用户」跨列 → `#|时间|资源|用户|操作|详情|IP` 且刷新持久 ✓；「详情」右缘手柄拖宽 +60px 生效 ✓；分页行 `.l5-pager` 与节点管理同类同构 ✓；列宽等比拉伸行为与节点一致（同为容器宽等比分布，非差异）✓
- [x] 5.5 回归：AuditLog 23 + mockupParity 159 + tableAnatomy + NodeList + clusters 273 passed；`vue-tsc -b` 0 错
