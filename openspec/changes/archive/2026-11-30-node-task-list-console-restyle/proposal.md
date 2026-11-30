# Proposal

## Why

节点任务中心（NodeTaskCenter.vue）是控制台语言改造批次中尚未改版的运维列表页。现状差集：旧 node-filter-bar（SearchInput 240 + 4 个 form-input select 130–170 + 行尾文件入口/刷新）；「状态」为下拉筛选（#85 要求 chips 形态）；表格为 a-table 裸解剖（无列宽自适应/拖序/列配置）；分页为 antd 内置；⋯ 为文本触发器（r5-③ 全站已退场）；批量条为自绘 nt-batch-bar（非 l5-batchbar 解剖）；无页头徽标。用户已批准设计稿 `docs/ui/Live-Artifact-5/proposal-c/node-tasks.html`，按其改造真实页，向节点管理全面对齐。

## What Changes

- **工具条对齐 nodes 口径**（TableToolbar）：搜索 150 → 分组 104 → 集群 120 → 类型 104 → 时间 104 → spacer → 暂存文件/任务源文件入口（带计数）→ 刷新 → 列配置 popover；「全部状态」下拉退役 → 状态 chips 行（8 态 + 权威计数，点击即筛）。
- **后端聚合**：新增 `GET /node-tasks/status-counts`（keyword/cluster/group/type/时间范围同口径过滤、不含 status 自身；返回 8 态计数 + clusters 涉及集群数——供页头徽标）。
- **表格 grid-table 解剖**：useFitColumnWidths（设计宽 #45/类型170/集群150/结果弹性445/时间210/操作110，含选择列 40）+ useColumnDragColumns + 列显隐配置（useColumnConfig 键 `node_task_standalone`，ALL_COLUMN_KEYS 由 columns 派生含 index）+ 分页改外置 ListPager（`:pagination="false"`）。
- **批量条**：自绘 nt-batch-bar → 共享 `.l5-batchbar` 解剖（has-sel 淡蓝、批量删除 danger btn-sm、取消选择）；能力集不变（仅批量删除——真实页裁决，不虚构批量操作）。
- **⋯ 触发器升级**：文本 ⋯ → StrokeIcon 三圆横排 + `l5-action-menu` + `a-menu-divider`（危险删除独占栏；取消/重试条件呈现与解释文案不变）。
- **页头徽标**（#92）：`N 涉及集群`（accent）+ `N 进行中`——不与状态 chips 重复总数。
- **零行为变化**：新建任务弹窗、暂存/任务源文件弹窗、详情（NodeTaskDetail 页 + 日志抽屉）、取消/重试/删除流、行勾选禁选规则（running/pending 不可勾）、3s 列表轮询、空态双形态、深链全部保留。

## Capabilities

### Modified Capabilities

- `task-center`（若 spec 缺失则 ADDED）：ADDED requirement「列表页控制台解剖」——工具条/chips/表格解剖/批量条/页头徽标向节点管理标准对齐；chips 计数 SHALL 为后端权威聚合。

## Impact

- `backend/app/api/v1/node_tasks.py`：status-counts 端点（global_router，注册于 `/{task_id}` 之前）。
- `backend/tests/test_node_task_status_counts.py`（新，先 RED）。
- `frontend/src/composables/useNodeTasks.ts`：`listNodeTaskStatusCounts()`。
- `frontend/src/views/NodeTaskCenter.vue`：工具条/chips/表格解剖/批量条/ListPager/徽标/dots 改造。
- `frontend/src/views/__tests__/NodeTaskCenter.test.ts`：断言随改版反转；`frontend/src/views/__tests__/mockupParity.source.test.ts`：增「节点任务」段。
- 验证：`vue-tsc -b` + 定向 vitest + 真机 Playwright 截图对照设计稿。
