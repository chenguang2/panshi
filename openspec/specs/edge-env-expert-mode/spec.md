# edge-env-expert-mode Specification

## Purpose
TBD - created by archiving change edge-env-expert-mode. Update Purpose after archive.

## Requirements

### Requirement: 普通页与专家页分离

`edge.env 配置` 普通页（`/edge-env`） SHALL 仅提供 `常用配置 | YAML 原文` 两个页签，SHALL NOT 包含普通/专家模式切换或专家页入口链接。专家能力 SHALL 位于独立页面 `/edge-env/advanced`（标题 `edge.env 高级配置`，带 `专家模式` 徽标），页签为 `全部参数 | YAML 原文`，并复用既有读取、发布、版本管理、节点选择与中继标注流程。两页权限 SHALL 均沿用 `edge_env`，不新增权限键。

#### Scenario: 普通页不混杂专家概念

- **WHEN** 用户打开 `/edge-env`
- **THEN** 页签只有 `常用配置` 与 `YAML 原文`
- **AND** 页面不出现普通/专家模式切换控件、不出现专家页跳转按钮或专家模式提示

#### Scenario: 专家页可达与标题标识

- **WHEN** 功能开关开启且用户具备 `edge_env` 权限并访问 `/edge-env/advanced`
- **THEN** 页面标题为 `edge.env 高级配置` 并显示 `专家模式` 徽标
- **AND** 页签为 `全部参数` 与 `YAML 原文`

### Requirement: 专家模式默认开启的功能开关

系统 SHALL 在 `features.yaml` 增加 `edge_env_expert_mode` 开关（默认开启：缺省/未列出按 opt-out 视为开启，仅显式 `false` 关闭）。显式关闭时侧边栏 SHALL NOT 显示 `edge.env 高级配置` 菜单项，前端 SHALL NOT 注册 `/edge-env/advanced` 路由（直接访问不可用）；开启或缺省时（mtime 热加载生效）菜单项出现且路由可用。进入条件为 `edge_env_expert_mode` 未显式关闭且用户具备 `edge_env` 权限。专家页复用现有 edge-env 后端 API，不新增接口，因此 SHALL NOT 对共享 API 加功能门控。

#### Scenario: 默认开启

- **WHEN** `features.yaml` 未配置 `edge_env_expert_mode` 或配置为 `true`，且用户具备 `edge_env` 权限
- **THEN** 侧边栏显示 `edge.env 高级配置`，点击进入 `/edge-env/advanced`
- **AND** 仅具备其他权限而无 `edge_env` 的用户看不到该菜单

#### Scenario: 显式关闭后不可见

- **WHEN** `features.yaml` 显式配置 `edge_env_expert_mode: false`
- **THEN** 侧边栏「边缘网络」下不显示 `edge.env 高级配置`
- **AND** 直接访问 `/edge-env/advanced` 按未知路由处理，不可进入专家页

### Requirement: 普通页常用配置与日志轮转补全

普通页 `常用配置` SHALL 保持当前 6 类：HTTP 对外监听（addr/ssl）、HTTP 管理面监听与上传上限、四层监听（addr/udp）、插件开关、日志轮转、受信地址。`plugin_attr.log_rotate` 编辑 SHALL 补全全局 `enable` 与按日志覆盖项的 `enable`、`compress`、`compress_delay`；修改仅以文本级写回对应 YAML 键，保留注释与未知字段。`ex_plugins` / `ex_stream_plugins` 的值为数字优先级（如 `1234`）或 `{enable, priority}` 对象时，普通页 SHALL NOT 将其显示为关闭开关，而显示「高级写法」提示并指向 YAML 原文，未修改时原文保持不变。

#### Scenario: 日志轮转补全编辑

- **WHEN** 用户在普通页切换 `plugin_attr.log_rotate.enable` 或某条 `logs.<path>` 的 `enable/compress/compress_delay`
- **THEN** 对应 YAML 键被更新（缺失时插入），其余日志轮转项与其他 `plugin_attr` 内容保持不变

#### Scenario: 高级插件写法不误显

- **WHEN** 配置为 `plugin_demo: 1234` 或 `plugin_demo: { enable: true, priority: 1234 }`
- **THEN** 普通页显示「高级写法」提示而非关闭开关
- **AND** 原始 YAML 在未编辑时逐字不变

### Requirement: 专家页字段目录驱动的全量参数

专家页 SHALL 按 `edgeEnvSchema.ts` 字段目录分组渲染全部已知字段（部署基础、进程与事件、HTTP 全局调优、HTTP 对外、HTTP 管理面、HTTP custom、四层代理、DNS、插件开关与 plugin_attr、顶层 edge），提供按路径/标签/说明搜索、分组折叠与展开全部/收起全部。未显式配置字段 SHALL 以空输入 + 默认值占位显示，且不得因进入页面或渲染表单而写入默认值到 YAML；仅用户实际修改时通过文本级编辑写回，保留注释、顺序与未知字段。

#### Scenario: 全部分组与搜索

- **WHEN** 用户进入专家页
- **THEN** 页面显示全部 10 个分组及其字段
- **AND** 搜索 `http2` 或 `resolver` 时仅显示匹配字段所在分组与字段，并自动展开命中分组
- **AND** 「展开全部 / 收起全部」可切换全部分组折叠状态

#### Scenario: 修改字段文本级写回

- **WHEN** 用户修改 `deploy.http.edge.http2` 为 `on` 或 `deploy.dns.resolver_timeout` 为 `3`
- **THEN** `editorContent` 仅修改对应路径的值（缺失时按缩进插入），其他行、注释、未知字段保持原样
- **AND** 页面进入未发布修改状态，diff 摘要随之更新

#### Scenario: 插件属性子表单

- **WHEN** 配置含 `plugin_attr.log_rotate / monitor / proxy_cache / security_corerule / traffic_limit_count`
- **THEN** 专家页按目录渲染相应字段（如 monitor 的 `metric_prefix/metric_sync_interval/metric_buckets`、proxy_cache 的 `valid` 与 `zones[]`、security_corerule 的 `rules`、traffic_limit_count 的 `local_ratio`）并支持文本级编辑
- **AND** 目录未覆盖的复杂子结构保持原文并提示前往 YAML 原文

### Requirement: 专家页敏感配置可编辑并强制风险提示与确认

专家页中 `edge.admin_key`、`edge.admin_encrypt_salt`、`edge.admin_decrypt_salt` SHALL 可编辑；`edge` 安全分组顶部 SHALL 显示高风险警告条，每个敏感字段旁 SHALL 显示高风险徽标；密钥/Key 值默认脱敏显示并提供显示/隐藏切换。修改敏感字段（含 `admin_key` 行增删/修改）时 SHALL 弹出确认框说明可能造成平台与 Edge 管理面鉴权或 SM4 通信失联；取消时恢复原值且不写 `editorContent`，确认后才写回并进入未发布修改状态。

#### Scenario: 敏感字段修改需确认

- **WHEN** 用户修改 `edge.admin_decrypt_salt`
- **THEN** 先显示风险确认框
- **AND** 点击取消后输入恢复原值，YAML 内容不变
- **AND** 点击确认后新值写入 `editorContent` 并标记未发布修改

#### Scenario: 脱敏展示

- **WHEN** 用户展开专家页 `edge` 安全分组
- **THEN** 分组顶部显示高风险警告条，敏感字段显示高风险徽标且值默认以掩码展示
- **AND** 用户可切换显示明文查看

### Requirement: 专家页未识别配置展示

专家页 SHALL 显示字段目录未收录的配置项路径摘要（至少覆盖顶层未知键与未知 `plugin_attr.<name>`）及「前往 YAML 原文」入口；未识别项 SHALL 在任何结构化编辑中保持原文，不得被删除或覆盖。

#### Scenario: 未识别项可见且不丢失

- **WHEN** edge.env 含未知顶层键或未知 `plugin_attr` 属性
- **THEN** 专家页显示「未识别配置（N 项）」卡片及路径摘要，点击入口切到 YAML 原文
- **AND** 在专家页修改其他字段后，未知项原文保持不变

### Requirement: 专家字段校验与发布拦截

专家页字段 SHALL 按目录类型做前端校验（整数/枚举/数值范围等）并展示行内错误；存在字段错误时点击发布 SHALL 被拦截并指出字段路径，不进入节点选择弹窗。

#### Scenario: 非法字段值拦截发布

- **WHEN** 用户在专家页把 `deploy.worker_rlimit_nofile` 改为非数字或把 `deploy.error_log_level` 改为非法枚举
- **THEN** 字段行内显示错误提示
- **AND** 点击发布时被拦截并提示具体字段路径

### Requirement: 专家页模块级开关与禁用态字段保护

专家页 `全部参数` 顶部 SHALL 提供「模块开关」区块，覆盖 `deploy.http`、`deploy.stream`、`deploy.http.edge`、`deploy.http.admin`、`deploy.http.edge.static`、`deploy.stream.edge`、`deploy.stream.admin` 七个模块；关闭 SHALL 通过将对应键名改为 `NO<key>` 文本级重命名实现（保留块内容、注释与未知字段），开启 SHALL 还原键名或补建空块。父模块禁用时其子模块开关 SHALL 禁用。模块禁用后，属于该模块的结构化字段 SHALL 显示禁止编辑提示而非可编辑控件，避免向 `NO` 模块写入或重建重复键。发布校验（前端与后端）SHALL 识别 `NOhttp` / `NOedge` / `NOadmin` 模块禁用态并跳过对应必需监听校验；无禁用标记时既有必填校验保持不变。

#### Scenario: 关闭并重新开启模块

- **WHEN** 用户在专家页关闭 `deploy.stream` 模块开关
- **THEN** `editorContent` 中 `stream:` 键名改为 `NOstream:`，其下监听/配置块与注释保持不变
- **AND** 属于该模块的字段显示「模块已禁用（deploy.NOstream）」，不可编辑
- **AND** 再次打开开关后还原为 `stream:` 且字段恢复可编辑

#### Scenario: 父模块禁用联动

- **WHEN** 用户关闭 `deploy.http` 模块
- **THEN** `deploy.http.edge` / `deploy.http.admin` / `deploy.http.edge.static` 子模块开关变为禁用态（父模块关闭）
- **AND** 已禁用的 HTTP 模块仍可一键重新开启

#### Scenario: 模块禁用的发布校验

- **WHEN** 配置中为 `NOhttp`（HTTP 模块禁用），或 `http` 下边缘/管理面为 `NOedge` / `NOadmin`
- **THEN** 前端与后端发布前校验 SHALL 跳过对应模块的 listen 必填校验并通过
- **AND** 未使用 NO 标记而缺失 `deploy.http.edge.listen` 或 `deploy.http.admin.listen` 时仍返回原错误文案

### Requirement: 专家页字段行紧凑单行布局与密码默认值显示

专家页 `全部参数` 的常规字段行 SHALL 与普通页参数配置区一致保持单行紧凑展示：字段描述不再占用独立换行（改为 `title` 悬浮提示），未配置提示由输入框 placeholder 承担（移除重复的默认值说明行），字段路径单行省略并带完整 `title`；模块开关行同样单行展示。密码类敏感字段（如 `edge.admin_encrypt_salt` / `edge.admin_decrypt_salt`）未在配置中显式设置时 SHALL 展示其默认值（Edge 默认 SM4 密钥 `a16bc20453da220f`），默认以掩码显示、点击「显示」后明文呈现默认值；`edge.admin_key` 各条 `key` 输入同样提供显示/隐藏切换。

#### Scenario: 字段行不产生多余换行

- **WHEN** 用户在专家页查看全部参数
- **THEN** 每个字段为单行：标签（过长省略，hover 显示描述/完整标签）+ 输入控件 + 路径单行省略，不再渲染独立的描述行与「未配置 · 默认 …」说明行
- **AND** 未配置字段的默认值仍通过 placeholder（`默认：…`）可见
- **AND** 监听/列表类行（`.ee-listen-row`）内序号、固定宽输入框、协议徽标、开关与删除按钮保持同一行，序号不因输入框被 `width:100%` 覆盖而换到上一行

#### Scenario: 未配置密码字段点击显示看到默认值

- **WHEN** 配置中未设置 `edge.admin_encrypt_salt` 或 `edge.admin_decrypt_salt`
- **THEN** 输入框以密码掩码展示默认值 `a16bc20453da220f`，点击「显示」后 input 切换为 text 并显示该默认值
- **AND** `edge.admin_key` 的 key 输入框（密码态）点击「显示」后可查看/隐藏实际 key

### Requirement: 专家页插件开关增删改名

专家页 `ex_plugins` / `ex_stream_plugins` 插件列表 SHALL 与普通页一致支持新增、删除、改名：每行显示序号、可编辑插件名、值编辑控件（布尔开关 / 数字优先级输入 / 对象高级写法只读提示）与删除按钮；新增 SHALL 通过行内待确认输入行完成（默认 `true`，Enter/失焦有效确认、Esc 取消，空名/非法字符/重名行内报错）。改名 SHALL 保留原值形态（布尔/数字/对象子块）与行内注释；删除最后一项 SHALL 移除对应分组块。所有操作 SHALL 文本级写回并复用共享校验 `validatePluginName`。

#### Scenario: 专家页新增/改名/删除插件

- **WHEN** 用户在专家页修改插件名、点击删除或点击「＋ 添加七层插件/四层插件」并输入有效插件名确认
- **THEN** 对应 `ex_plugins` / `ex_stream_plugins` 条目被更新，注释、顺序、优先级与未知字段保持不变；非法/重名输入不写入并显示行内错误，Esc 取消不改变配置

### Requirement: 专家页配置摘要展示高级配置分组

专家页右侧「配置摘要」 SHALL 展示高级配置自己的项目集合：顶部「模块开关」（启用/总数、禁用/未配置数量），以及 `EDGE_ENV_GROUPS` 的 10 个字段分组（分组标题、字段总数、`code` 与已配置项数）；SHALL NOT 展示普通页摘要项（HTTP 对外监听 / HTTP 管理面 / 自定义 include / 四层监听 / 插件开关 / 日志轮转 / 受信地址）。点击分组项 SHALL 清空搜索、展开该分组、高亮并滚动定位；点击模块开关项 SHALL 定位到模块开关卡片。

#### Scenario: 专家页摘要与定位

- **WHEN** 用户在专家页查看右侧配置摘要
- **THEN** 摘要列出「模块开关」与 10 个高级配置分组（部署基础、进程与事件、HTTP 全局调优、HTTP 对外、HTTP 管理面、HTTP 自定义 include、四层代理、DNS、插件开关与 plugin_attr、顶层 edge）
- **AND** 点击某分组项后该分组展开并出现在可视区域且短暂高亮

### Requirement: 专家页编辑区高度随工作台可用空间自适应

桌面三栏布局下，中间编辑区（`.ee-expert` / 普通页 `.ee-form`） SHALL NOT 使用固定 `max-height` 截断高度；其高度 SHALL 填充工作台中间栏的可用高度（由节点栏/检查器决定的行高，经 `.ee-center { contain: size }` 排除内容 intrinsic 高度对网格行高的撑大），仅当内容超过可用高度时才在编辑区内部滚动。收起全部分组后展开最底部分组时 SHALL 完整显示且不出现多余滚动条/底部空白；展开全部超出可用高度时 SHALL 在编辑区内滚动而不撑高整页。

#### Scenario: 收起全部后展开顶部分组

- **WHEN** 用户在专家页点击「收起全部」，再展开最底部的「顶层 edge」分组
- **THEN** 分组内容完整显示，编辑区高度等于中间栏可用高度，不出现滚动条，底部无空白区域

#### Scenario: 展开全部

- **WHEN** 用户点击「展开全部」
- **THEN** 编辑区保持填充中间栏可用高度并在内容超出时内部滚动，不撑高整个工作台页面；普通页结构化表单同样填满可用高度

### Requirement: 专家组表格卡片化视觉（方案 B）

专家页每个展开的配置分组 SHALL 使用可见表格卡片承载字段：分组头 SHALL 为浅灰底栏 + 1px 实线边框 + 圆角，标题 13px/600；字段列表外包 `expert-fields-card`（1px 实线边框、圆角、`overflow: hidden`、surface 背景），字段行 `padding: 6px 10px`，行间以 `1px solid var(--border)` 实线分隔（移除浅虚线），字段行 hover/focus-within 使用淡 accent 背景。字段网格列宽 SHALL 为 `190px minmax(150px, 1fr) minmax(140px, 220px)`（wide 为 `190px minmax(0,1fr)`）；列表型子表单保留自身边框并收窄圆角至 `radius-sm`。

#### Scenario: 字段表格线与分组卡片

- **WHEN** 用户在专家页展开任一分组
- **THEN** 分组头显示浅灰栏与实线边框，字段列表位于带边框圆角卡片内，字段行之间为实线分隔
- **AND** 宽自定义字段（监听/插件/受信地址等）在卡片内不溢出，1600/1366/1280 视口无横向溢出
