# Tasks: l3-closing-batch（立项前复核三度收窄后的 as-built 范围，见设计页）

## 1. 快件（R-2 / R-1 撤销 / NotFoundView 钉死）

- [x] 1.1 DbMigrationHistoryCard 548 行 11.5px → 11px（R-2）
- [x] 1.2 R-1 撤销登记（DbMigrationCard 11.5px 为 uxReview 设计裁决，保持不动；审计文档同步）
- [x] 1.3 NotFoundView EmptyState 消费断言（达标钉死）

## 2. NodeTaskDetail 对齐（唯一需动手页）

- [x] 2.1 16px 越档修正（按宿主语境取 --fs-head(17) 或 --fs-title(15)）
- [x] 2.2 加载/空态组件化核对（EmptyState/骨架族接入或确认达标）
- [x] 2.3 基线 node-task-detail.html：随首次真机截图回补（mockupParity 先以实现达标断言覆盖）

## 3. 达标确认断言（Tools / ClickHouseConfig 基线已在）

- [x] 3.1 l3Closing.source.test.ts：四页断言组（NotFoundView 消费 EmptyState / Tools+ClickHouse 基线存在 / NodeTaskDetail 音阶达标 / R-2 归并 + R-1 保持）

## 4. 验证与收口

- [x] 4.1 `npx vue-tsc -b` EXIT 0 + 全量 vitest 零失败
- [x] 4.2 真机截图（NodeTaskDetail 修后）+ `openspec validate --all` 收口 + tasks 勾选
