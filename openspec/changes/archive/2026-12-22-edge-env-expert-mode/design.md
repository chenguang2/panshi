# Design: edge-env-expert-mode

## 依赖

依赖进行中的 `edge-env-workbench-redesign`（三栏工作台、文本级编辑、普通页 6 类、`log_rotate` / `trusted.addrs`）。本变更将专家能力独立成页并默认开启。

## D1 页面与入口

- **普通页 `/edge-env`**（`EdgeEnv.vue`）：
  - 无模式切换、无专家页入口链接；页签 `常用配置 | YAML 原文`。
  - 结构化仅保留当前 6 类（HTTP 对外监听、HTTP 管理面监听 + 上传上限、四层监听、插件开关、日志轮转、受信地址），补全 log_rotate 漏项，高级插件写法给 YAML 原文提示。
- **专家页 `/edge-env/advanced`**：
  - 标题 `edge.env 高级配置`，标题旁 `专家模式` 徽标；页签 `全部参数 | YAML 原文`。
  - 独立组件 `EdgeEnvAdvanced.vue` 或共享工作台组件的 expert 模式；必须复用现有 `EdgeEnv.vue` 的读取/发布/版本/节点选择/中继标注/离开保护实现（抽共享 composable/子组件，不复制业务逻辑）。
  - 侧边栏「边缘网络」下增加 `edge.env 高级配置`，仅 feature gate 开启时渲染。
  - 入口/面包屑/活动菜单：路由 `/edge-env/advanced`，与 `/edge-env` 由最长前缀 `sidebarActive` 自然区分；两页互不提供跳转按钮（开启开关后用户从侧边栏进入）。
- **权限**：沿用 `edge_env`，不新增权限键；后端 API 复用现有 edge-env 路由（无新增端点/无权限改动）。

## D2 功能开关（默认开启）

- `backend/features.yaml` 增加顶层开关 `edge_env_expert_mode: true`（缺省/未列出默认开启，仅显式 false 关闭），并同步 `product/features.yaml` 与 features 文档。
- 前端：`features.ts` 类型/默认值补键；`router/index.ts` 的 `featureRouteMap` 注册 `/edge-env/advanced`；侧边栏菜单项带 `feature: 'edge_env_expert_mode'`；开关关闭时菜单不显示、路由不注册（直接访问按既有未知路由处理）。
- 权限顺序：访问者需同时具备 `edge_env` 权限（菜单/路由既有权限过滤）且 `edge_env_expert_mode` 开启。
- 后端门控说明：专家页不新增后端接口，全部复用既有 `edge_env` API；若对共享 API 挂 feature 依赖会把普通页一并关闭，故本开关为前端入口/路由级开关，不修改共享 API 门控（记录为 AGENTS #61 的适用边界；若后续专家页新增独立端点，须按该条补 router 级依赖）。
- 打开方式：改 `features.yaml` 后按既有 mtime 热加载机制生效，无需重启。

## D3 字段目录 `edgeEnvSchema.ts`

- 字段元数据：`path/label/type/default/options/group/normalVisible/sensitive/description/validate`；类型含 `text|number|boolean|select|string-list|object|array-object|password`。
- 专家分组（10 组）：部署基础、进程与事件、HTTP 全局调优、HTTP 对外（edge）、HTTP 管理面（admin）、HTTP custom、四层代理（stream）、DNS、插件开关与 plugin_attr、顶层 edge（受信地址/安全）。
- 普通页字段集合（`normalVisible` 只作目录标注，普通页模板保持现状）包含 6 类 + log_rotate 补全字段。
- 复杂子结构：
  - `plugin_attr.log_rotate`（全局 `enable/interval/rotate/compress/compress_delay` + logs 项 `enable/interval/rotate/compress/compress_delay`）
  - `plugin_attr.monitor`（`metric_prefix/metric_sync_interval/metric_buckets`）
  - `plugin_attr.proxy_cache`（`valid`、`zones[]` 的 `name/memory_size/disk_path/disk_size/disk_levels`）
  - `plugin_attr.security_corerule.rules`、`plugin_attr.traffic_limit_count.local_ratio`
  - `edge.trusted.addrs`、`edge.admin_key[]`（role/name/key）、`edge.admin_encrypt_salt`、`edge.admin_decrypt_salt`
- 字段目录外键由未知配置检测列出（顶层未知键 + 未知 `plugin_attr.<name>` 路径摘要，最多 N 条 + 其余计数），引导到 YAML 原文；任何结构化操作不得删除未知键。
- 字段编辑统一走通用文本级 `setValueAtPath`/`removeKeyAtPath` 等函数，保留注释、顺序、未知字段；缺失路径按缩进插入；未修改的字段不写入默认值。

## D4 专家页交互

- 顶部工具条：搜索（匹配路径/标签/说明，命中自动展开对应分组）、分组计数、展开全部/收起全部。
- 分组折叠：默认展开有显式配置值的分组，未配置分组折叠；点击分组头展开/收起。
- 字段行解剖：标签 + 路径 + 输入/开关/下拉/列表/密码 + 默认值占位/说明；类型校验错误行内红字。
- 高级插件写法：数字优先级 / `{enable, priority}` 对象在专家页以提示 + 可编辑结构化字段呈现；无法结构化部分保留原文并提示 YAML 原文。
- 未识别配置卡片位于专家页表单末尾。

## D5 敏感项（可编辑 + 风险提示 + 确认）

- 提案用户确认：`edge.admin_key`、`edge.admin_encrypt_salt`、`edge.admin_decrypt_salt` 在专家页可编辑，需提示风险。
- `edge` 安全分组顶部常驻高风险警告条；字段旁 `高风险` 徽标；密码类输入默认脱敏，带显示/隐藏切换。
- 修改敏感字段（含 `admin_key` 行增删）触发确认弹窗（接入 `useModalA11y`）：「确认修改高风险安全配置？」说明可能导致平台与节点管理面鉴权/SM4 通信失联；取消恢复原值且不写 `editorContent`，确认后才写回为未发布修改。发布仍走既有 diff/发布流程。

## D6 普通页

- 保持现有 6 类与布局；页签 `常用配置 | YAML 原文`。
- 补全 log_rotate `enable` 与按日志 `enable/compress/compress_delay`。
- `ex_plugins`/`ex_stream_plugins` 解析区分 boolean / number / object：非布尔值显示提示「高级写法：1234（请在 YAML 原文中编辑）」而非关闭开关；未修改时原文不变。
- 普通页不出现专家模式菜单/链接/提示文字。

## D7 验证

- 单测：schema 分组/字段/默认值；文本级编辑；普通页补全与高级插件提示；专家页搜索/折叠/占位不写回/字段校验/敏感确认取消与确认/未识别；feature 关闭时路由不存在/菜单隐藏；feature 开启时侧边栏与直达路由可用；权限仅 `edge_env`。
- 守卫：`modalA11yCoverage`、`pageHeaderActions`、`micSidebar`/`sidebarActive` 相关、`permissionGroups`、`clusterNodesFullFetch`、`relayRouteMetaSingleSource`、`Chat` etc 更新并全绿；`vue-tsc -b`、eslint。
- 真机：开关显式 false 时普通页无专家入口、直达 `/edge-env/advanced` 不可用；默认开启（缺省/true）时侧边栏出现高级配置并可用；1600/1366/1280 无横向溢出；控制台 0 error。
