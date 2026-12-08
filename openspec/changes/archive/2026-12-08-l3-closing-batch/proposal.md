# Proposal: l3-closing-batch（收尾批 · 战役附录）

## Why

战役五批收官后的登记在册收尾项：L3 剩余页对齐（批次④ S-4 延后）+ G12 残留（审计文档 R-1/R-2）。**立项前复核（2026-12-08）**：

- **NotFoundView 已达标**：已消费 EmptyState 组件（批次②集成时完成，批次④截图确认）——从 L3 清单**移除**，仅余基线登记问题。
- **R-1 重新定性**：DbMigrationCard 783 行的 11.5px 是**注释在案的设计裁决**（「裸警示文本：无底/无边/11.5px/400」，uxReview 批次产物）——非音阶归并遗留，**保持不动**；R-2（HistoryCard 548 行 11.5px）无此类注释，维持为归并项。
- 其余三页（NodeTaskDetail / Tools / ClickHouseConfig）为真实对齐工作量。

## What Changes

1. **NodeTaskDetail 对齐**（842 行，任务详情页）：表现层 token 化审计 + 对齐修复（#38 域语义零改动），基线回填 proposal-c（node-task-detail.html）。
2. **Tools 对齐**（1855 行，工具聚合页）：同上，基线刷新（tools.html 已存在则更新）。
3. **ClickHouseConfig 对齐**（901 行，配置表单页）：同上，基线回填（clickhouse-config.html 已存在则更新）。
4. **R-2 归并**：DbMigrationHistoryCard 548 行 11.5px → 11px；**R-1 撤销**（设计裁决在案，保持 11.5px）。
5. **NotFoundView**：仅登记「已达标」（无需改动）；如需守卫覆盖可加一行源码断言（消费 EmptyState），随批顺带。

## 决策记录

- D-1：四页对齐 = 表现层 token/音阶/组件化对齐，页面功能语义零改动（对齐 G12 审计的「无实质偏离」基线预期，工作量主要在 NodeTaskDetail）。
- D-2：R-1 撤销（设计裁决优先于音阶归并规则）；R-2 执行。
- D-3：基线回填节奏 = 每页对齐完成后即回填（与批次④ Metrics 同款）。

## Capabilities

### 修改

- `page-skeleton-modernization`（既有能力扩展）：L3 收尾对齐的验收标准并入。

## Impact

- NodeTaskDetail/Tools/ClickHouseConfig 三页表现层 + NotFoundView 断言顺带 + DbMigrationHistoryCard 一处字号；proposal-c 两基线更新一新。
- 风险：NodeTaskDetail 体量最大（M）；三页均有既有测试需同步核对。
