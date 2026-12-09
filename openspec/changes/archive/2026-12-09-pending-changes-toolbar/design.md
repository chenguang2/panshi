# Design: pending-changes-toolbar

## D1 工具条行

PageHeader 之下、内容区之上插入共享 `TableToolbar`：

- `v-model:mode="viewMode"`（'group' | 'flat'，TableToolbar 内建 seg 分组|平铺）
- `:show-count="false"`（#86：总数只由 chips/页头承担——页头已有 待发布 N / 集群 N）
- `#mode-extra`：`v-if="viewMode === 'group'"` 单钮（`data-test="fold-all"`），文案 `pageHasFolded ? '全部展开' : '全部收起'`，title 对齐 NodeList 写法
- 右簇保留刷新（页面级刷新已在 PageHeader actions，工具条不重复）

## D2 折叠语义（band 对齐 #87④）

- `pageHasFolded = computed(() => bands.value.some(b => !b.expanded))`（只看当前 band 集）
- `toggleFoldAll()`：目标 = pageHasFolded（有折叠 → 全体展开；无 → 全体收起）
- 折叠状态存于 band.expanded（现有字段），切平铺不丢；展开 band 仍惰性扫描（现状 loadBand 逻辑不动）

## D3 平铺形态

- 单张 a-table（`:pagination` 走 usePagination.paginationProps，客户端分页 20/页；数据已全量在手）
- 列：`#`（index+1，单页无跨页）/ 集群 / 资源域 / 资源 / 版本 / 操作（发布、差异——差异仅 diffable 行渲染，复用现有行为）
- 行键：`${band.clusterId}-${row.key}`（修跨集群键碰撞）；数据源 = bands 展平（loading band 跳过其行、以表格上方扫描条呈现）
- 失败域细条：`band.failedDomains` 非空的集群在表格上方渲染一行（域名 + 重试钮 @click reloadBand）
- a-table 挂组件测试用 `__tests__/helpers/aTableStub.ts`（#54）；空态 `#emptyText`（#57）

## D4 测试（PendingChanges.test.ts 扩展）

1. 工具条 seg 存在，默认 group
2. 折叠一 band → 钮文案变「全部展开」→ 点击 → 全部展开 + 文案回「全部收起」（pageHasFolded 翻转）
3. 平铺模式：band DOM 隐藏、a-table 渲染、行数 = 各 band rows 之和、集群列显示集群名
4. 模式切换保留折叠态（平铺切回分组，折叠 band 仍折叠）
5. 平铺隐藏折叠钮（#87④）
