# task-center Specification

## Purpose
TBD - created by archiving change node-task-list-console-restyle. Update Purpose after archive.

## Requirements

### Requirement: 列表页控制台解剖

节点任务列表页 SHALL 采用控制台列表页标准解剖（mockup-parity-standard，对齐节点管理）：第一行工具条（搜索 150 / 分组 104 / 集群 120 / 类型 104 / 时间 104 / 暂存文件与任务源文件入口 / 刷新 / 列配置），第二行「状态」chips 行（8 态 + 权威计数，点击即筛），grid-table 表格解剖（结果合并列 = 状态胶囊 + mono 计数 + 分段进度条 + 失败归因；时间列 mono + 耗时；进行中行显示已用时），`.l5-batchbar` 批量条（仅批量删除 + 取消选择），外置 ListPager 分页条，页头徽标为涉及集群数与进行中数。

- 状态 chips 计数 SHALL 来自后端聚合端点（与列表业务筛选同口径、不含 status 自身）。
- 进行中/待执行任务 SHALL NOT 可勾选（既有规则保留）。
- ⋯ 触发器 SHALL 为三圆横排图标；取消/重试/删除 SHALL 按任务状态条件呈现并携带常驻解释。
- 新建任务/暂存文件/任务源文件/详情/取消/重试/删除 SHALL 零行为变化。

#### Scenario: 状态 chips 权威计数与筛选

- **WHEN** 用户点击「失败」chips
- **THEN** 列表请求携带 status=failed 且仅返回失败任务；chips 计数来自 status-counts 聚合端点

#### Scenario: 批量删除

- **WHEN** 用户勾选已完成任务并点击「批量删除」
- **THEN** 行为与改造前一致（确认 → 删除记录与日志），批量条按 l5-batchbar 解剖呈现

#### Scenario: 列配置个性化

- **WHEN** 用户取消勾选「集群」列并拖宽「结果」列
- **THEN** 表格即时生效且刷新后保留（node_task_standalone 存储键）
