# user-management-ui 变更 Delta

## ADDED Requirements

### Requirement: 列表页控制台解剖

用户管理列表页 SHALL 采用控制台列表页标准解剖（mockup-parity-standard，对齐节点管理）：第一行工具条（搜索 150 / 角色 104 / 刷新 / 列配置），第二行「状态」chips 行（全部/启用/禁用 + 权威计数，点击即筛），grid-table 表格解剖（序号列恒展示、角色双色胶囊、启/禁管理开关、权限与集群标签 ≤3 + 「+N」、mono 创建时间、⋯ 三圆横排触发器 + 危险组独占栏菜单），外置 ListPager 分页条，页头徽标为角色维度（管理员/普通用户计数）。

- 状态 chips 计数 SHALL 来自后端聚合端点（与列表业务筛选同口径、不含 status 自身），SHALL NOT 用分页抽样估算。
- 角色双色胶囊（管理员=accent 淡底 / 普通用户=success 淡底）SHALL 保留既有语义。
- 工具条 SHALL NOT 重复展示总条数；「状态」筛选 SHALL NOT 以下拉形态回归。
- 启用/禁用开关合一交互（点击弹确认）、删除危险菜单解释、空态双形态 SHALL 零变化。

#### Scenario: 状态 chips 权威计数与筛选

- **WHEN** 用户点击「禁用」chips
- **THEN** 列表请求携带 status=0 且仅返回禁用用户；chips 计数来自 status-counts 聚合端点

#### Scenario: 列配置个性化

- **WHEN** 用户取消勾选「可访问集群」并拖宽「权限」列
- **THEN** 表格即时生效且刷新页面后配置保留（user_standalone 存储键）

#### Scenario: 既有能力零回退

- **WHEN** 用户执行新建/编辑/重置密码/启用禁用/删除/关键字与角色筛选/空态清除筛选
- **THEN** 行为与改造前一致
