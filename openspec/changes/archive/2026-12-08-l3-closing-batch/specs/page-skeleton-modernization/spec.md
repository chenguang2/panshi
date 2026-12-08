# 变更影响：l3-closing-batch

## ADDED Requirements

### Requirement: L3 收尾对齐验收标准

NodeTaskDetail / Tools / ClickHouseConfig 三页 SHALL 达到对齐验收：字号 ∈ 音阶（设计裁决在案者除外）、色值走 token（var 兜底合法）、空态/加载态走批次②共享组件、页面功能语义零改动；对齐完成即 SHALL 回填 proposal-c 基线（node-task-detail 新建、tools/clickhouse-config 更新）并由 mockupParity 断言覆盖。NotFoundView SHALL 保持 EmptyState 组件消费（既有达标状态钉死）。

#### Scenario: 对齐验收三查

- **WHEN** 源码守卫扫描三页
- **THEN** 无音阶外字号（裁决在案除外）、无硬编码 hex、语义零变化（既有测试全绿）

#### Scenario: NotFoundView 达标钉死

- **WHEN** 源码守卫检查 NotFoundView
- **THEN** 空态经 EmptyState 组件消费（回归即红）

#### Scenario: 基线断言

- **WHEN** mockupParity 运行
- **THEN** 三页基线存在且关键值一致

### Requirement: R-1/R-2 处置记录

DbMigrationCard 11.5px 裸警示文本 SHALL 保持（uxReview 设计裁决在案，非归并遗留）；DbMigrationHistoryCard 11.5px SHALL 归并为 11px。

#### Scenario: R-1 保持

- **WHEN** 检查 DbMigrationCard 危险徽签字号
- **THEN** 保持 11.5px/400（注释在案的设计裁决）

#### Scenario: R-2 归并

- **WHEN** 检查 DbMigrationHistoryCard 字号
- **THEN** 无 11.5px 残留（已归并 11px）
