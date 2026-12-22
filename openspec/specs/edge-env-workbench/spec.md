# edge-env-workbench Specification

## Purpose
TBD - created by archiving change edge-env-workbench-redesign. Update Purpose after archive.

## Requirements

### Requirement: 工作台三栏布局与节点栏

`edge.env 配置` 页面 SHALL 使用三栏工作台布局：左侧节点栏（约 232px）、中间配置工作区、右侧检查器（约 284px），底部为全宽状态条；PageHeader 动作为「版本管理」（secondary）、「发布」（唯一 primary）。读取入口 SHALL 统一放在选中节点卡内（见「读取入口统一至选中节点卡」）。

左侧节点栏 SHALL 顶部提供共享 `ClusterSelect`（保持 `:model-value="activeClusterId"` 受控 + `@change` 契约），下方为节点卡片列表：每张卡片显示 `{ip}:{management_port}`、在线/离线状态徽标、节点 Edge 路径；选中节点高亮并在 `selectedNodeId` 中保持受控；仅选中节点卡内 SHALL 显示显式「读取配置」按钮（`ee-node-read`），点击才发起读取流程（无双击/Enter 等隐式执行）。
节点栏按选项 1 口径 SHALL NOT 显示节点级版本/同步状态徽标，也 SHALL NOT 为这些信息请求后端字段；成功读取某节点配置后 SHALL 在该节点卡片显示本会话读取时间（`HH:mm:ss`），未读取节点不显示时间，切换集群后清空本会话读取记录。切换节点/集群 SHALL 沿用既有 dirty 确认流程与 URL `cluster_id` 同步。

#### Scenario: 选择集群后显示节点卡片

- **WHEN** 用户选择集群且该集群有节点
- **THEN** 左侧节点栏 SHALL 渲染全部节点卡片，每张显示 IP:管理端口、在线/离线徽标与 Edge 路径
- **AND** 节点栏不出现版本号或「已同步/配置落后」类同步徽标

#### Scenario: 读取成功后记录本会话读取时间

- **WHEN** 用户对选中节点读取配置成功（SSE `content` 事件）
- **THEN** 该节点卡片 SHALL 显示「本会话读取 HH:mm:ss」
- **AND** 未读取的其他节点不显示读取时间

#### Scenario: 离线节点读取拦截

- **WHEN** 选中的节点状态为离线（`status !== 1`），用户点击选中节点卡内的「读取配置」
- **THEN** 页面 SHALL 提示节点离线、无法读取实时配置，SHALL NOT 发起读取 SSE 请求

#### Scenario: 未选集群 / 集群无节点

- **WHEN** 用户未选择集群
- **THEN** 页面 SHALL 显示「请先选择一个集群」
- **WHEN** 已选集群没有节点
- **THEN** 页面 SHALL 显示「当前集群无节点，无法管理 edge.env」与「请先在集群管理中为该集群添加节点」引导

### Requirement: 结构化配置与 YAML 原文双模

中间工作区 SHALL 提供「结构化配置」与「YAML 原文」两个页签，默认激活「结构化配置」。编辑器内容为空时 SHALL 显示独立 `.ee-empty-card` 引导卡（文案包含「在左侧选中节点后点击「读取配置」载入当前配置」），SHALL NOT 渲染结构化表单或 YAML 编辑器。

结构化配置页签 SHALL 展示并允许编辑：
- `deploy.http.edge.listen` 监听行列表：地址输入、SSL 开关（即时显示 HTTP/HTTPS 徽标）、添加/移除；
- `deploy.http.admin.listen` 监听行列表：地址输入、添加/移除；
- `deploy.http.admin.client_max_body_size` 输入框；
- `deploy.stream.edge.listen` 监听行列表：地址输入、UDP 开关（即时显示 UDP/TCP 徽标）、添加/移除；
- `ex_plugins` 与 `ex_stream_plugins` 插件开关列表。

表单变更 SHALL 以文本级方式修改 `editorContent`（保持 YAML 注释、顺序与表单未识别字段）；每条监听列表至少保留一条项，移除最后一条时 SHALL 提示并不修改。`YAML 原文` 页签 SHALL 使用 `MonacoEditor`（`language="yaml"`）绑定 `editorContent`，用户切换页签时保留当前 `editorContent`；当结构化解析失败（YAML 非法或缺少必需结构）时，结构化页签 SHALL 显示回落提示并提供切到 YAML 原文的入口，不得覆盖或丢失原文。

#### Scenario: 默认进入结构化页签

- **WHEN** 页面已读取节点配置且内容可结构化解析
- **THEN** 默认显示结构化配置表单，字段值与当前 YAML 内容一致
- **AND** 切到「YAML 原文」后渲染 Monaco 编辑器并保留原内容

#### Scenario: 增删监听与切换 SSL/UDP

- **WHEN** 用户在对外监听点击「添加对外监听」或切换某行 SSL 开关
- **THEN** `editorContent` SHALL 在 `deploy.http.edge.listen` 块内对应新增/修改该行，其余注释与未知字段保持原样
- **AND** HTTP/HTTPS 徽标与右侧配置摘要计数即时更新

#### Scenario: 管理面上限就地对齐

- **WHEN** `deploy.http.admin.client_max_body_size` 低于平台上限且用户点击「按平台对齐」
- **THEN** `editorContent` SHALL 仅将管理面该键值改为 `{平台上限}m`（缺失时在该 admin 块内补写），其余内容逐字保持
- **AND** 上限警示与检查项随内容更新消失/转绿

#### Scenario: 插件开关

- **WHEN** 用户切换插件开关
- **THEN** `editorContent` SHALL 在对应 `ex_plugins` / `ex_stream_plugins` 内将该插件值改为 `true`/`false`，保留其他键与注释

#### Scenario: 结构化解析回落

- **WHEN** 当前 `editorContent` 不是合法 YAML 或缺少 `deploy.http.edge/admin.listen` 必需结构
- **THEN** 结构化页签 SHALL 显示无法结构化解析的提示与「前往 YAML 原文」入口，SHALL NOT 修改或清空 `editorContent`

### Requirement: 右侧检查器与发布前信息

右侧检查器 SHALL 展示：
- **发布前检查**：YAML 结构可解析、必填字段完整、监听端口范围合法、上传上限（含低于平台时的告警说明）；
- **配置摘要 + 快速定位**：HTTP 对外监听/管理面/四层监听/插件开关的数量与摘要；点击条目 SHALL 定位（滚动并短暂高亮）到结构化页签的对应区块；
- **变更**：与当前基线（最近读取配置）的差异行数 `+N −M`、未发布修改状态；点击「查看变更 diff」SHALL 打开既有 LCS diff 确认弹窗；
- **文件信息**：节点路径下 edge.env、来源节点、最近读取时间。

上传上限警示条（`data-test="edge-limit-hint"` 的 `ee-warn-bar`）、底部状态条（来源、`● 未发布修改`、`data-test="edge-limit-chip"`）SHALL 保留既有语义；既有读取进度弹窗、发布 diff/节点选择/进度/重试流程、版本管理、`validateEdgeEnvConfig` 字段校验与离开/刷新保护 SHALL 保持可用。

#### Scenario: 检查器随内容实时更新

- **WHEN** 结构化表单把管理面上限改为与平台一致
- **THEN** 发布前检查对应项 SHALL 从告警变为通过
- **AND** 顶部上限警示条消失、底部上限胶囊显示 `ok` 态

#### Scenario: 快速定位

- **WHEN** 用户点击检查器「四层监听」摘要条目
- **THEN** 页面 SHALL 激活结构化页签并滚动到 `deploy.stream` 区块，短暂高亮该区块

#### Scenario: 无结构与复杂内容不丢数据

- **WHEN** 用户读取到包含未知字段与注释的 edge.env
- **THEN** 在结构化表单仅修改已知字段后，未知字段与注释 SHALL 原样保留在 `editorContent` 中
- **AND** 发布差异弹窗与既有发布字段校验仍按完整 `editorContent` 运算

#### Scenario: 节点栏本会话时间随读取更新

- **WHEN** 读取成功后再次切换到另一节点并读取成功
- **THEN** 两个节点卡片分别保留各自本会话读取时间，选中状态与来源状态条同步当前节点

### Requirement: 日志轮转与受信地址结构化设置

结构化配置页签 SHALL 提供以下两个区块（与其余区块同样按扁平分节呈现），并支持文本级编辑保留注释、顺序与未知字段：

- **日志轮转**（`plugin_attr.log_rotate`）：未配置时显示提示与「启用日志轮转配置」按钮（插入默认 `interval: 1h`、`rotate: 6`、`compress: true`、`compress_delay: true` 块）；已配置时展示并允许编辑 `interval`、`rotate`、`compress`、`compress_delay`，以及 `logs.<path>` 按日志覆盖列表（路径可改名，可修改 `interval`/`rotate`、添加与删除覆盖项）。
- **受信地址**（`edge.trusted.addrs`）：展示并允许修改、添加、删除 CIDR 地址列表；缺失 `edge`/`trusted`/`addrs` 块时添加操作 SHALL 创建对应块；删除最后一项 SHALL 移除 `addrs` 块。

右侧配置摘要 SHALL 包含「日志轮转」「受信地址」条目，点击可定位到对应区块；区块缺失时摘要显示未配置/0 条。

#### Scenario: 编辑日志轮转字段与开关

- **WHEN** 当前 edge.env 包含 `plugin_attr.log_rotate`
- **THEN** 结构化页签显示轮转周期（默认 `1h`）、保留份数（`6`）、压缩与延迟压缩开关，以及按日志覆盖列表（如 `logs/process.log` 的 `1d` / `30`）
- **AND** 修改任意字段 SHALL 仅改对应 YAML 值，保留该行注释与 `plugin_attr` 下其他插件属性

#### Scenario: 未配置时启用日志轮转

- **WHEN** 当前 edge.env 不含 `plugin_attr.log_rotate`
- **THEN** 区块显示「启用日志轮转配置」按钮；点击后 SHALL 追加默认 `plugin_attr.log_rotate` 块（已有 `plugin_attr` 时在其下补 `log_rotate`），不覆盖其他内容
- **AND** 启用后字段可继续编辑

#### Scenario: 按日志覆盖增删改

- **WHEN** 用户添加、改名或删除按日志覆盖项
- **THEN** `plugin_attr.log_rotate.logs` 中 SHALL 增删/改对应日志键；新路径与已有路径冲突时 SHALL 提示并恢复原路径
- **AND** 删除最后一条覆盖项时 SHALL 移除 `logs` 块

#### Scenario: 受信地址增删改

- **WHEN** 当前 edge.env 含 `edge.trusted.addrs`
- **THEN** 区块逐行展示地址列表并支持原地修改
- **AND** 点击「添加受信地址」SHALL 向列表追加新条目（缺失 `edge`/`trusted`/`addrs` 时创建块），删除最后一项 SHALL 移除 `addrs` 块
- **AND** 顶层 `edge` 下其他字段与注释保持不变

### Requirement: HTTP 自定义 include 结构化设置

普通页结构化配置的 HTTP 层 SHALL 解析并展示 `deploy.http.custom.include` 文件列表，提供逐项编辑、删除与「添加 include 文件」操作；列表位于 HTTP 层 `client_max_body_size` 之后，右侧配置摘要 SHALL 展示「自定义 include」条目（条数与路径摘要）并支持定位。所有编辑 SHALL 为文本级写回并保留注释、未知字段与其他 `custom` 键；配置缺失 `custom`/`include` 块时添加操作 SHALL 创建嵌套块。

#### Scenario: 修改与增删自定义 include

- **WHEN** 当前 edge.env 含 `deploy.http.custom.include`
- **THEN** 普通页 HTTP 层展示 include 行列表（序号 + 路径输入 + CONF 徽标 + 删除按钮），修改路径/添加/删除均文本级写回对应列表项
- **AND** 注释、`deploy.http.custom` 下其他键与其他顶层字段保持不变

#### Scenario: 缺失 custom/include 时添加

- **WHEN** 当前 edge.env 不含 `deploy.http.custom.include`
- **THEN** 显示「未配置自定义 include」与添加按钮；点击后创建 `deploy.http.custom.include` 块并追加条目

### Requirement: 插件开关增删改名

普通页「插件开关」的 `ex_plugins`（七层）与 `ex_stream_plugins`（四层）两组 SHALL 支持插件条目新增、删除、改名；每行显示序号、可编辑插件名、布尔开关或「高级写法」提示、删除按钮。新增 SHALL 通过行内待确认输入行完成：默认值 `true`，按 Enter 或失焦且名称有效时写入，Esc 取消；空名、非法字符、同组重名 SHALL 拒绝并保留输入行提示。删除最后一项 SHALL 移除对应顶层分组块。数字优先级/对象等高级写法在普通页 SHALL 只读展示（保留「请在 YAML 原文中编辑」提示），允许改名与删除且保留原值与注释。所有编辑 SHALL 为文本级写回，保留注释、顺序、未知字段与同组其他插件。

#### Scenario: 新增与校验插件

- **WHEN** 用户点击「＋ 添加七层插件」并在待确认行输入 `new_plugin` 后按 Enter
- **THEN** `ex_plugins` 追加 `new_plugin: true`（分组缺失时创建），待确认行关闭；输入 `bad name!` 或同组重名时显示行内错误且不写入 YAML
- **AND** 按 Esc 取消待确认行不改变 YAML

#### Scenario: 删除与改名插件

- **WHEN** 用户删除或改名某插件条目
- **THEN** 改名保留原值形态（含对象子块）与行内注释，重复/非法名恢复原名；删除保留同组其他项与注释
- **AND** 删除分组最后一项时移除整个 `ex_plugins` / `ex_stream_plugins` 块，其他顶层内容（含尾部注释）保持不变
