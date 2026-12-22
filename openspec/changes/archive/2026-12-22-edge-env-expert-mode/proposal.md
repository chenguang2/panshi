# Proposal: edge-env-expert-mode

## Why

用户在对 edge.env 工作台与专家模式设计讨论后裁定：不要把「普通/专家」做成同一页的模式开关（与 `结构化配置 | YAML 原文` 页签挤在一起较混乱）；专家能力应**独立页面/独立入口、默认不开启**，普通页只保留精简配置。用户确认三点：

1. 普通页页签改为 `常用配置 | YAML 原文`；专家能力独立到独立菜单项「edge.env 高级配置」。
2. 专家页仍可编辑 `edge.admin_key / admin_encrypt_salt / admin_decrypt_salt`，但必须提示风险并二次确认。
3. 专家页沿用现有 `edge_env` 权限，不新增权限键；功能总开关默认开启。

## What Changes

- **普通页 `/edge-env`**：移除一切模式切换/专家入口；页签改名 `常用配置 | YAML 原文`；结构化内容保持当前 6 类（HTTP 对外监听、HTTP 管理面监听与上传上限、四层监听、插件开关、日志轮转、受信地址），补全 `plugin_attr.log_rotate` 的全局 `enable` 与按日志 `enable/compress/compress_delay`；`ex_plugins`/`ex_stream_plugins` 的布尔值以外写法（数字优先级 / `{enable, priority}` 对象）不再误显为关闭开关，而是给出「高级写法，请在 YAML 原文中编辑」提示（不链接专家页，也不提专家模式）。
- **专家页 `/edge-env/advanced`**：顶部提供「模块开关」区块（HTTP / Stream 及 edge/admin/static 子模块，NO 前缀重命名禁用、保留块内容；禁用模块字段阻止编辑），独立路由页面，标题 `edge.env 高级配置` + `专家模式` 徽标；页签 `全部参数 | YAML 原文`；复用同一读取/发布/版本/节点选择工作流；展示字段目录驱动的全量已知字段（分组、搜索、折叠、默认值占位、对象/数组子表单、字段级校验）、敏感项风险提示/脱敏/确认、未识别配置卡片。
- **功能开关（默认开启）**：`features.yaml` 新增 `edge_env_expert_mode: true`；开关关闭时侧边栏不显示「edge.env 高级配置」且路由不注册（`featureRouteMap`），直接访问不可用；开启后菜单与路由出现。权限沿用 `edge_env`（不新增权限键）。
- **字段目录与编辑层**：新增 `frontend/src/config/edgeEnvSchema.ts`（路径/标签/类型/默认值/分组/敏感/校验）；扩展 `frontend/src/utils/edgeEnvStructure.ts` 通用文本级设置与 plugin_attr/edge 敏感项编辑、未知路径摘要。
- 校验：前后端 YAML 结构校验允许 `NOhttp`/`NOedge`/`NOadmin` 模块禁用态。
- 不在本变更：后端业务接口（专家页复用既有 edge-env API）、数据库、发布/版本语义。

## Capabilities

### New Capabilities

- `edge-env-expert-mode`: 独立专家页 `/edge-env/advanced` 与默认开启的功能开关、字段目录驱动的全量字段结构化编辑、日志轮转补全、高级插件写法提示、敏感字段风险确认、未识别配置展示。

### Modified Capabilities

（无；依赖进行中的 `edge-env-workbench-redesign` 能力。）

## Impact

- 前端：新增 `frontend/src/config/edgeEnvSchema.ts`、`frontend/src/views/EdgeEnvAdvanced.vue`（或共享工作台组件的专家页入口）；改造 `frontend/src/views/EdgeEnv.vue`（移除模式切换、普通页页签/补全/提示）、`frontend/src/utils/edgeEnvStructure.ts`、`frontend/src/router/index.ts`、`frontend/src/components/AppSidebar.vue`/菜单定义与 `features.ts` 类型；`features.yaml` 相关文档/示例。
- 配置：`backend/features.yaml`（及 `product/features.yaml` 如适用）增加 `edge_env_expert_mode: true`。
- 测试：新增 schema/专家页/功能开关守卫与交互测试；更新 EdgeEnv、路由、侧边栏、权限分组相关守卫。
- 设计稿：`docs/ui/tmp/edge-env-expert-mode.html`（`?page=normal` 普通页 / `?page=advanced` 专家页）及截图 `docs/ui/tmp/edge-env-expert-mode-shots/`。
- 无数据库变更；专家页复用既有后端 API，无新增路由端点。
