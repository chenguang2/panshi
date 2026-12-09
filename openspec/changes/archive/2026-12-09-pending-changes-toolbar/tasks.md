# Tasks: pending-changes-toolbar

## 1. 工具条行（D1/D2）

- [x] 1.1 TableToolbar 接入（v-model:mode + show-count false + #mode-extra 折叠钮，分组限定）
- [x] 1.2 pageHasFolded / toggleFoldAll（语义对齐 #87④：有折叠→全部展开，无→全部收起）

## 2. 双形态

- [x] 2.1 平铺：单表 + 集群列 + 行键集群前缀（修跨集群碰撞救援）；分页在底层数据切片
- [x] 2.2 失败域行（集群名并入「加载失败」文案 + 重试 rescans 该集群）
- [x] 2.3 操作列接线（发布经 executePublish 单一入口 + 差异经 PublishPreviewModal）

## 3. 筛选区 + 状态 chips（用户补全指令）

- [x] 3.1 filters 槽：SearchInput + 全部分组（含未分组）+ ClusterSelect（全部集群）+ 筛出提示
- [x] 3.2 状态 chips 行（#85 形态）：全部 / 待发布集群 / 已全部发布，集群维度计数与筛选
- [x] 3.3 筛选语义：关键词隐藏无匹配组；分组/集群/状态仅圈定范围（已全部发布组保留）

## 4. 家族化重构（用户指令：与其他页面共用件，不自造；含分页新形态）

- [x] 4.1 分组换装 `useListClusterGrouping` + `ClusterGroupRow`（组标记行、折叠态按 clusterId、chips 数量徽章自动前置）
- [x] 4.2 分页换装 `ListPager` 外置分页条（`:pagination="false"`，组标记行不占页容量）
- [x] 4.3 组头 colSpan 协议（列 `customCell` 首列整行 + `custom-row` 挂 `.l5-group-row`）——修「组头每列渲染一份」
- [x] 4.4 行携带 `cluster_id` + `cluster_name`（蛇形）供分组键与组标签（修「集群 #N」兜底）
- [x] 4.5 扫描结果整对象换装（新增键不触发 Object.values 观察者，真机实测计数卡 53/235）
- [x] 4.6 序号 `#` 列宽 45（#59）+ nowrap

## 5. 卡结构对齐（用户指令：与节点管理同区一张卡）

- [x] 5.1 外层 `table-container l5-card` 包住工具条 + 状态行 + 表格 + 分页；删自造 `.pc-table-wrap` 卡样式
- [x] 5.2 真机程序化核验：四区全部 in-card（对照节点管理同值）

## 6. 收口

- [x] 6.1 PendingChanges.test.ts 11 用例（组标记行/折叠翻转/平铺/失败隔离/空态/ListPager/筛选/chips/行键）+ tableAnatomy 守卫
- [x] 6.2 真机验收：235 行、折叠（6 行）、平铺（20 行含集群列）、卡结构 + 截图归档
- [x] 6.3 `npx vue-tsc -b` EXIT 0 + 全量 vitest 3884 零失败 + openspec validate 收口
