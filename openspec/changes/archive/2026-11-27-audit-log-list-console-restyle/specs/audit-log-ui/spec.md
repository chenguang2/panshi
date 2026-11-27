# audit-log-ui 变更 Delta

## ADDED Requirements

### Requirement: 列表页控制台解剖

审计日志列表页 SHALL 采用控制台列表页标准解剖（mockup-parity-standard，对齐节点管理）：第一行工具条（搜索 150 / 用户 104 / 资源 120 / IP 104 / 时间范围 240 / 刷新 / 列配置），第二行「操作」chips 行（动词大类 + 权威计数，点击即筛），grid-table 表格解剖（序号列恒展示、mono 时间/IP、三色调操作标签、默认模板详情显示「—」），页头徽标为补充维度（资源类型数 + 全库最早记录时间）。工具条 SHALL NOT 重复展示总条数（总数只由 chips「全部 N」与分页条承担）。

- 操作大类计数 SHALL 来自后端聚合端点（与列表业务筛选同口径、不含操作大类自身），SHALL NOT 用分页抽样估算全量。
- 动词大类归类 SHALL 为稳定规则：update→更新；create/batch_create→创建；delete/batch_delete/history_delete/cleanup→删除；publish/rollback→发布；view_credential 与 *_credential→凭据查看；其余→其他。
- 列配置 SHALL 支持显隐勾选与列宽/列序个性化（序号列恒展示、不进勾选），配置持久化且与独立页键分立。
- 「记录量较大，建议归档历史数据」提示 SHALL 保留（达阈值出现在 chips 行右端）。

#### Scenario: 操作 chips 权威计数与筛选

- **WHEN** 用户进入审计日志页并点击「删除」chips
- **THEN** chips 计数来自 action-counts 聚合端点（全库口径），列表请求携带 category=delete 且仅返回删除类操作

#### Scenario: 列配置个性化

- **WHEN** 用户在列配置弹窗取消勾选「IP」并拖宽「详情」列
- **THEN** 表格即时隐藏 IP 列、详情列宽生效；刷新页面后配置保留（audit_log_standalone 存储键）

#### Scenario: 既有能力零回退

- **WHEN** 用户使用关键字/时间范围/用户/资源/IP 筛选、导出 CSV/Excel、执行归档清理、点击行查看详情抽屉
- **THEN** 行为与改造前一致
