# relay-region-management Specification

## Purpose

中继区域管理页（`RelayGateways.vue`）的列表/拓扑视图控制台解剖：工具条（搜索/视图切换/刷新/列配置）、状态 chips 行、grid-table 表格列与行内动作家族、页头补充维度徽标、指引横幅折叠形态，统一对齐节点管理页（清单见 `openspec/specs/table-anatomy`、`list-pagination` 等标准）。视图骨架与链路语义见 `relay-region-topology-view`，本规格只约束页面解剖。

## Requirements

### Requirement: 列表页控制台解剖

中继区域管理 SHALL 采用控制台列表页标准解剖（mockup-parity-standard，对齐节点管理）：第一行工具条（搜索 150 / 拓扑|表格 seg / 刷新 / 列配置），第二行「状态」chips 行（全部/启用/禁用/清单缺组，前端聚合计数，点击即客户端过滤），grid-table 表格解剖（区域列名称+区域码徽标、网关两腿双行 HTTP/SSH 标签、状态胶囊+清单缺组警示、挂接 mono 计数、健康三态、更新时间 dash mono、行内动作 = 测试 ghost + 下发配置 op-pub + ⋯ 三圆横排菜单），静态「共 N 个区域」条数行，页头徽标为挂接集群数与网关主机数。

- 行内动作家族 SHALL 按「写/入口类 = op-pub、读/执行类 = btn-ghost」划分：下发配置 = op-pub，测试 = btn-ghost。
- 表格视图行内动作容器 SHALL 具备布局解剖（inline-flex + 相邻等距）：任意相邻两颗动作按钮的间距 SHALL 相等（8px，对齐拓扑视图 `.th-actions` 与节点页「发布→⋯ 8px」全站基准）；SHALL NOT 出现部分按钮贴死（0px）、部分带间距的不等距形态（2026-12-01 用户实测：「测试↔下发配置」0px vs「下发配置↔⋯」6px）。
- 操作列（「操作」列名与单元格）SHALL 左对齐（antd 默认，与节点/路由/上游操作列同口径）；SHALL NOT 对操作列设 `align: 'right'`（2026-12-01 用户实测：列名靠右、应为靠左）。
- 拓扑视图（默认视图）SHALL 保留五段流卡片解剖与装机 checklist；其头部行内动作 SHALL 与表格同家族。
- 「更多」菜单 8 项（编辑/挂接集群/初始化网关/配置跳板转发/查看配置/查看凭据/禁用/删除）SHALL 零文案变化，删除 danger 独占栏且挂接数 >0 时禁用。
- 指引内容 SHALL 收进一行横幅 + 展开/收起，SHALL NOT 占用首屏主视觉。

#### Scenario: 状态 chips 过滤

- **WHEN** 用户点击「禁用」chips
- **THEN** 表格与拓扑视图均仅显示禁用区域（客户端过滤，前端聚合计数）

#### Scenario: 行内动作家族

- **WHEN** 查看任一区域行
- **THEN** 「测试」为 ghost muted 形态、「下发配置」为 op-pub accent 形态、「更多」为三圆横排触发器
- **AND** 「测试↔下发配置」与「下发配置↔⋯」两段间距相等（各 8px）
- **AND** 「操作」列名靠左对齐（单元格内容同为左对齐）

#### Scenario: 既有能力零回退

- **WHEN** 用户执行新建/编辑/测试/初始化/下发/跳板配置/预览/凭据/禁用/删除/拓扑交互
- **THEN** 全部行为与改造前一致（本需求只改间距/对齐呈现，零逻辑变化）
