# Proposal

## Why

用户管理页（UserList.vue）是控制台语言改造批次里尚未改版的系统管理列表页。现状差集：工具条为 SearchInput 240 + 两枚 a-select 130 + 「共 N 个用户」计数的旧 filter-bar；「状态」以下拉筛选（#85 要求 chips 形态）；表格为 a-table 裸解剖；分页为 antd 内置；⋯ 触发器仍是文本 `⋯`（r5-③ 全站已退场）；无列配置、无页头徽标。用户已批准设计稿 `docs/ui/Live-Artifact-5/proposal-c/users.html`（真实数据 1:1、可交互），按其改造真实页，向节点管理全面对齐。

## What Changes

- **工具条对齐 nodes 口径**（TableToolbar 共享件）：搜索 150 → 角色 104 → spacer → 刷新 → 列配置 popover；「状态」下拉退役 → 状态 chips 行（全部/启用/禁用 + 权威计数，点击即筛）；「共 N 个用户」退役（#86：总数只由 chips「全部 N」+ 分页条承担）。
- **后端聚合**：新增 `GET /admin/users/status-counts`（keyword/role 同口径过滤、不含 status 自身；返回 total/enabled/disabled/admin/user 五计数——角色两计数供页头徽标，状态三计数供 chips）。
- **表格 grid-table 解剖**：grid-table 类 + useFitColumnWidths（设计宽 #45/用户名150/角色110/状态90/权限280/可访问集群240/创建时间110/操作100，总宽 1105，权限列弹性吸收）+ 表头拖宽/拖序 + 列显隐配置（ColumnConfigPopover + useColumnConfig 键 `user_standalone`，ALL_COLUMN_KEYS 由 columns 派生含 index——audit 回归教训，顺序重建走 resolveOrderedColumns 单点）；分页改外置 ListPager（`:pagination="false"`，与节点管理同款页码行）。
- **⋯ 触发器升级**：文本 `⋯` → StrokeIcon 三圆横排 + `action-trigger-btn` 锚点（r5-③）；菜单补 `l5-action-menu` 类与 `a-menu-divider`（危险组独占栏，menu-item-stack 解释保留）。
- **页头徽标**（#92）：`<PageStatBadges>`——`N 管理员`（accent）+ `N 普通用户`（角色维度=补充维度，不与状态 chips 重复）。
- **零行为变化**：新建/编辑弹窗、集群选择器、删除确认、启用/禁用开关合一交互（含确认）、重置密码、深链、空态双形态、非 admin 隐藏操作列全部保留；角色双色胶囊样式不变。

## Capabilities

### Modified Capabilities

- `user-management-ui`：ADDED requirement「列表页控制台解剖」——工具条/chips/表格解剖/列配置/页头徽标向节点管理标准对齐；chips 计数 SHALL 为后端权威聚合。

## Impact

- `backend/app/api/v1/users.py`：status-counts 端点（注册于 `/{user_id}` 之前避免路径遮蔽）。
- `backend/tests/test_user_status_counts.py`（新，先 RED）；`backend/tests/test_security_guard.py` 补匿名采样。
- `frontend/src/views/UserList.vue`：工具条/chips/表格解剖/列配置/页头徽标/ListPager 改造。
- `frontend/src/api/users.ts`：status-counts 客户端。
- `frontend/src/views/__tests__/UserList.test.ts` / `UserList.pagination.test.ts`：断言随改版反转。
- `frontend/src/views/__tests__/mockupParity.source.test.ts`：增「用户管理」源码守卫段。
- 验证：`vue-tsc -b` + 定向 vitest + 真机 Playwright 截图对照设计稿。
