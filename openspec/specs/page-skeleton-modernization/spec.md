# page-skeleton-modernization Specification

## Purpose

页面骨架现代化契约：Login 表现层重建（token 化、装饰清零、认证契约不动）、Metrics 两页统一语言实装与基线回填、G12 残余差异审计纪律（清单先行批准后修）。现代化战役批次④（frontend-page-skeleton-modernization）建立。

## Requirements

### Requirement: Login 表现层契约

Login 页 SHALL 使用统一 token 体系（背景深底 + accent 微光、卡片 border 化、40px 输入 + accent 聚焦光晕），SHALL NOT 保留装饰性元素（Bearer 密钥点行、下划线式忘记密码）；`#username` / `#password` id 契约（AGENTS #1）、记住我、强制改密弹窗与认证流 SHALL 零改动。

#### Scenario: 重建后登录流不回退

- **WHEN** 输入管理员账密并提交
- **THEN** 登录成功且跳转概览；id 选择器（#username/#password）仍被 Playwright 测试消费

#### Scenario: 强制改密弹窗共存

- **WHEN** 默认口令守卫开启且使用种子口令登录
- **THEN** ForceChangePasswordDialog 强制弹窗行为不变（Login.vue 内挂载点保留）

#### Scenario: 表现层断言

- **WHEN** 源码守卫检查 Login.vue
- **THEN** 不含 Bearer 装饰行与下划线忘记密码；含聚焦光晕样式与 #username/#password id

### Requirement: Metrics 两页统一语言实装

MetricsDashboard 与 Metrics SHALL 按已批示例实装统一语言（headline 大数 mono + tabular-nums + 收字距 → 折线 → 表格数字列右对齐），SHALL 回填 proposal-c 两份基线页并由 mockupParity 断言覆盖；#64 头部统计口径（窗口聚合，禁「最近一桶」头部）SHALL 不变。

#### Scenario: 动线与口径双达标

- **WHEN** 打开指标总览
- **THEN** headline 大数为窗口聚合口径（#64），排版走音阶 token，数字列右对齐

#### Scenario: 基线断言生效

- **WHEN** mockupParity 运行
- **THEN** 两页断言通过（基线页存在且关键值一致）

### Requirement: G12 残余差异审计纪律

深层组件（迁移进度抽屉 / 操作日志跳转 / 安装指南块 / DatabaseManagement 门控后补）的残余差异 SHALL 按 mockup-parity 五步法产出审计清单（清单先行、批准后修），SHALL NOT 在无清单状态下直接修改四页深层组件样式。

#### Scenario: 审计清单产出

- **WHEN** 批次④执行审计
- **THEN** `docs/refactoring/g12-residual-audit-<date>.md` 含逐元素量测表与修复建议，待逐条批复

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
