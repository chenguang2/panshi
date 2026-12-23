# edge-env-section-cards Specification

## Purpose
TBD - created by archiving change edge-env-section-cards. Update Purpose after archive.

## Requirements

### Requirement: 普通页配置节大类卡

普通页 `常用配置` 的五个配置节（HTTP 层 `deploy.http`、四层代理 `deploy.stream`、插件开关、日志轮转 `plugin_attr.log_rotate`、受信地址 `edge.trusted.addrs`）SHALL 各以一张大类卡呈现：卡片头为浅底条（标题 + 描述 + 计数 + 折叠箭头），节内全部小节（如对外监听 / 管理面监听 / 上传上限 / 自定义 include）SHALL 收进同一卡体内；小节间 SHALL 以分隔线 + 小节标题区隔。SHALL NOT 引入表格列头（列名行）。卡内既有元素（监听列表盒、＋添加按钮、上传上限行、插件分组）SHALL 保持既有样式。

#### Scenario: 大类内容整卡归属

- **WHEN** 用户展开 HTTP 层卡片
- **THEN** 对外监听、管理面监听、管理面上传上限、自定义 include 均在同一卡片边框内，卡片头显示「HTTP 层 deploy.http」与计数
- **AND** 小节之间以分隔线 + 小节标题（如「管理面监听 admin.listen」）区隔，无表格列头行

### Requirement: 普通页配置节折叠与全部收起展开

普通页配置节卡片头 SHALL 可点击折叠/展开（键盘 Enter/Space 可达，`aria-expanded` 双向同步），收起后 SHALL 只剩卡片头（保留计数摘要）。页签条右端 SHALL 提供单颗「全部收起 / 全部展开」上下文按钮（存在任一展开时显示「全部收起」，全收起时显示「全部展开」）；按钮 SHALL 仅在结构化内容已加载、当前为 `常用配置` 页签且非专家模式时显示。折叠 SHALL 为纯呈现层：SHALL NOT 写入 `editorContent`、SHALL NOT 产生未发布修改。折叠状态 SHALL 会话内保持（切换节点或页签不重置）、SHALL NOT 持久化，进页 SHALL 默认全展开。右侧「配置摘要」点击定位时，已折叠的目标节 SHALL 自动展开并滚动闪烁高亮。

#### Scenario: 节头折叠与全部按钮

- **WHEN** 用户点击「日志轮转」卡片头
- **THEN** 该卡收起为仅剩卡片头（计数可见），`editorContent` 与未发布修改状态不变
- **AND** 页签条按钮显示「全部收起」；点击后五个大类全部收起、按钮变为「全部展开」；再点击全部展开

#### Scenario: 摘要定位自动展开

- **WHEN** 「四层代理」卡片处于收起状态且用户点击右侧配置摘要中的「四层监听」条目
- **THEN** 该卡片自动展开并滚动至可视区域，短暂闪烁高亮

### Requirement: 专家页分组大类卡

专家页 `全部参数` 的十个字段分组 SHALL 以与普通页同款的大类卡呈现：卡片头浅底条（标题行 + 描述第二行 + 计数 + 折叠箭头），分组描述 SHALL 位于卡片头内而非卡体；模块开关卡底色 SHALL 对齐卡片头底色。分组折叠、搜索过滤、展开全部/收起全部与配置摘要定位语义 SHALL 保持不变。分组卡 SHALL 设置 `flex-shrink: 0`——编辑区容器（`.ee-expert`）为高度受限的纵向 flex 容器，`overflow: hidden` 的 flex 子项会失去内容最小高度自动保护而被压缩裁切。

#### Scenario: 收起后卡片只剩头部条

- **WHEN** 用户点击任一分组卡片头收起
- **THEN** 该卡收起为仅剩卡片头（标题、代码路径与计数可见），卡片高度不因 flex 压缩而小于卡片头自然高度
- **AND** 搜索命中的字段所在分组自动展开、展开全部/收起全部照常工作

### Requirement: 专家页 string-list 字段表格盒

专家页 string-list 类字段（`lua.package.lpath` / `lua.package.cpath` / `lua.package.dpath` 等目录内全部 string-list 字段）SHALL 以表格盒渲染：盒边框 + 行间分隔线 + 输入列自适应宽度 + 「＋添加项」收为盒底虚线行，与监听字段（`admin.listen` / 四层监听）的监听盒同构；未配置时盒内 SHALL 显示空态提示。

#### Scenario: string-list 字段盒化展示

- **WHEN** 配置含 `deploy.http.lua.package.lpath` 列表且用户展开其所在分组
- **THEN** 该字段渲染为带边框的行列表，各行输入框自适应拉宽、行间以分隔线区隔，「＋添加项」位于盒底
- **AND** 未配置的 string-list 字段盒内显示空态提示

### Requirement: 四层管理面监听字段按监听编辑器渲染

`deploy.stream.admin.listen`（stream 模块管理监控 socket）SHALL 按监听条目编辑器渲染（地址行 + 移除 + 添加），SHALL NOT 以字符串列表渲染。其值形态 SHALL 兼容监听条目数组（`- addr: unix:…`）与裸字符串（`listen: unix:…`，按单条监听解析）；编辑写回 SHALL 走文本级监听路径。该字段为可选监控 socket，SHALL 允许删除至空（不受「监听列表至少保留一条」约束）；其余监听列表（HTTP 对外 / HTTP 管理 / 四层对外）的至少保留一条约束保持。任何字段的输入框 SHALL NOT 显示对象序列化字面量（`[object Object]`）。

#### Scenario: 对象数组值正确显示

- **WHEN** 配置含 `deploy.stream.admin.listen: [{addr: unix:conf/edge_stream_monitor.sock}]` 且用户进入专家页
- **THEN** 该字段渲染监听行，输入框显示 `unix:conf/edge_stream_monitor.sock`
- **AND** 全页任何输入框不出现 `[object Object]`

#### Scenario: 裸字符串形态兼容

- **WHEN** 配置写作 `deploy.stream.admin.listen: unix:logs/edge_stream_monitor.sock`（裸字符串）
- **THEN** 结构化解析按单条监听处理，专家页渲染一行地址输入，添加/移除照常文本级写回
