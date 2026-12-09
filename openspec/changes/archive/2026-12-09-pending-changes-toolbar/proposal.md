# Proposal: pending-changes-toolbar（待发布聚合工具条行：分组/平铺/批量折叠）

## Why

待发布聚合页（PendingChanges.vue）的集群 band 缺少与节点/上游/路由三独立列表页一致的「分组|平铺 / 全部收起|全部展开」工具条行（用户 2026-12-08 指令：「也和节点管理一样」）。band 本身已是按集群分组（clusterId 键 + 展开态 + 域扫描），缺的是**模式切换与批量折叠**两件事。

## What Changes

1. **TableToolbar 工具条行**（PageHeader 与内容之间）：`v-model:mode` 分组|平铺 seg（TableToolbar 内建，`:show-count="false"` 对齐 #86）；`#mode-extra` 槽渲染批量折叠单钮（`pageHasFolded ? '全部展开' : '全部收起'`），**仅分组模式显示**（平铺隐藏，对齐 #87④）。
2. **筛选区（as-built 补全，用户指令 2026-12-08）**：filters 槽 = SearchInput（资源名/集群关键词）+ 全部分组下拉（含 未分组）+ 全部集群下拉（ClusterSelect allow-all）+ 筛出提示——与节点管理同区同款；**状态 chips 行**（#85 单一形态）：全部 / 待发布集群 / 已全部发布（集群维度计数）。语义：关键词=找具体条目（无匹配 band 隐藏）；分组/集群/状态=圈定范围（「已全部发布」band 保留）。
3. **分组模式** = 现状集群 band（叠加筛选视图）；批量折叠语义对齐 #87④：`pageHasFolded = bands.some(!expanded)`，toggleFoldAll 全体翻转；折叠状态跨模式切换保留（band.expanded 不因切平铺丢失）。
4. **平铺模式** = 单张 a-table（客户端分页，数据已全量在手）：列 = `#` 序号（#59 跨页公式不适用——单页内 index+1）/ 集群 / 资源域 / 资源 / 版本 / 操作（发布 + 差异，复用现有行为）；行键补集群前缀（现 `${domain}-${id}` 跨集群会撞）；band 失败域在表格上方以细条呈现（重试复用 reloadBand）。
5. 折叠/扫描交互不变：band 展开仍惰性触发域扫描；折叠不取消已扫数据。

## 决策记录

- D-1：折叠语义在 band 对象上直接实现（`useListClusterGrouping` 是 a-table 行模型 + 组标记行注入，不适配 band-DOM 自绘页面）；**语义逐条对齐 #87④**（单按钮上下文切换 / pageHasFolded 只看当前 / 平铺隐藏），命名保持同款（pageHasFolded/toggleFoldAll）。
- D-2：平铺 = 全量数据客户端分页（bands 扫描本就 fetchAllApiPages 全量），无新后端端点。
- D-3：TableToolbar 复用内建 seg（不手写第三种造型，#73/#54 家族纪律）。

## Capabilities

### 修改

- `pending-changes-toolbar`（新能力）：聚合页工具条行与双形态契约。

## Impact

- 仅前端：PendingChanges.vue（工具条 + 平铺表格 + 折叠语义）+ PendingChanges.test.ts 扩展；无后端。
- 风险：低——分组形态现状不变；平铺为新增分支。
