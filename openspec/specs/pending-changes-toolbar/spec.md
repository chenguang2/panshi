# pending-changes-toolbar Specification

## Purpose

待发布聚合页（PendingChanges）与节点/上游/路由列表页家族的展示层一致性：共用 TableToolbar（筛选区 + 分组|平铺 + 批量折叠）、状态 chips 行、useListClusterGrouping 组标记行、ListPager 外置分页，且工具条/状态行/表格/分页同处一张卡（对齐节点管理）。2026-12-08 用户裁定：不再自造页面私有形态，一律复用家族共用件。

## Requirements

### Requirement: 待发布聚合页复用列表页家族共用件

待发布聚合页 SHALL 使用与节点/上游/路由列表页相同的展示层共用件，不得自造页面私有的分组/分页/工具条实现：

- 工具条：共享 `TableToolbar`（`v-model:mode` 分组|平铺 + `#filters` 槽 = SearchInput / 全部分组下拉（含「未分组」）/ ClusterSelect「全部集群」/ 筛出提示 + `#mode-extra` 批量折叠单钮，仅分组模式显示）
- 状态行：`.l5-chiprow` 状态 chips（#85 单一形态），维度 = 全部 / 待发布集群 / 已全部发布
- 分组：`useListClusterGrouping`（组标记行 `ClusterGroupRow`，组标签取行 `cluster_name`，首列 `customCell` colSpan 整行协议；折叠态按 clusterId 保存、跨模式保留）
- 分页：`ListPager` 外置分页条（表格 `:pagination="false"`，分页在底层数据切片，组标记行不占页容量）；序号 `#` 列宽 45（#59）
- 行数据 SHALL 携带 `cluster_id` 与 `cluster_name`（蛇形，供分组键与组标签）

#### Scenario: 分组形态

- **WHEN** 页面处于分组模式
- **THEN** 每个集群一条组标记行（真实集群名 + 条数 + 域数 chips），待发布行按域 chip/差异/发布渲染，组可折叠

#### Scenario: 平铺形态

- **WHEN** 切换到平铺
- **THEN** 无组标记行、表格含集群列、折叠钮隐藏，分页与序号仍由 ListPager/家族公式承担

#### Scenario: 筛选语义

- **WHEN** 输入关键词
- **THEN** 无匹配行的集群组与「已全部发布」组隐藏并显示筛出计数；分组/集群/状态筛选仅圈定范围（「已全部发布」组保留）

#### Scenario: 扫描结果整对象提交

- **WHEN** 逐集群扫描完成
- **THEN** 扫描结果集 SHALL 以整体替换方式提交给视图（新增键不触发 Object.values 观察者，2026-12-08 真机实测曾致计数/行视图停留在部分扫描快照）
