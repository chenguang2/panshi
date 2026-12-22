# Tasks

## 1. TDD 红灯

- [x] 1.1 新增 `frontend/src/config/__tests__/edgeEnvSchema.test.ts`：分组/字段覆盖、默认值、normalVisible 过滤、敏感标记、校验规则、插值占位
- [x] 1.2 扩展 `frontend/src/utils/__tests__/edgeEnvStructure.test.ts`：通用按路径设值/删除/插入、log_rotate enable 与按日志 flag、monitor/proxy_cache/security_corerule/traffic_limit_count、edge admin_key/salts、未知路径摘要、ex_plugins 数字/对象解析
- [x] 1.3 扩展 `frontend/src/views/__tests__/EdgeEnv.test.ts`：模式切换不丢状态/偏好记忆、专家模式分组渲染与默认占位不写回、搜索折叠、字段编辑写回、敏感字段确认取消/确认、未识别卡片、普通模式高级插件提示、日志轮转补全

## 2. 实现

- [x] 2.1 新增 `frontend/src/config/edgeEnvSchema.ts`（目录、分组、类型、默认值、敏感、校验）
- [x] 2.2 扩展 `edgeEnvStructure.ts`：通用 `setValueAtPath`/`removeKeyAtPath`、插件与 edge 字段编辑、`log_rotate` 补全、`ex_plugins` 值类型保留、未知路径摘要
- [x] 2.3 普通页 `EdgeEnv.vue`：移除模式切换/专家入口、页签改 `常用配置`、log_rotate 补全、高级插件提示
- [x] 2.4 专家页 `EdgeEnvAdvanced.vue`（共享读取/发布/版本工作流）：分区/搜索/折叠/字段控件/对象列表、未识别卡片、敏感警告+脱敏+确认弹窗（接入 useModalA11y）、字段校验与发布拦截
- [x] 2.5 功能开关与入口：`features.yaml`/product/features/文档补 `edge_env_expert_mode: false`；`featureRouteMap` 注册 `/edge-env/advanced`；侧边栏菜单项带 feature 键（权限沿用 `edge_env`）
- [x] 2.6 样式对齐现有工作台解剖并补充专家分组/搜索/风险提示/脱敏控件样式

## 3. 验证

- [x] 3.1 新增与受影响前端测试全绿；源码守卫（uxReviewM / modalA11yCoverage / pageHeaderActions / clusterNodesFullFetch / relayRouteMetaSingleSource / toastOverlayZIndex）通过
- [x] 3.2 `npx vue-tsc -b` 0 error；改动文件 eslint 0 error（仅既有 warning）
- [x] 3.3 真机验收（localhost:12345）：普通/专家切换、搜索折叠、字段编辑写回、敏感确认取消/确认、未知配置、高级插件提示、dirty 保持；1600/1366/1280 无横向溢出；控制台 0 error；截图存档
- [x] 3.4 `openspec validate --all`

## 4. 验证记录（2026-12-21）

- 后端开关：`backend/features.yaml` 增加 `edge_env_expert_mode: false`；`backend/app/core/features.py` `KNOWN_FEATURES` 登记；相关后端测试 `test_features*.py` / `test_system_features.py` 115 passed。
- 前端实现：
  - `src/config/edgeEnvSchema.ts`（10 分组 / 96 字段目录 + 校验）；`src/utils/edgeEnvStructure.ts` 扩展通用路径/列表/对象数组编辑、log_rotate 补全、插件高级写法 rawKind、未知路径采集
  - `src/components/EdgeEnvExpertForm.vue`（专家页表单：搜索/折叠、字段编辑/校验、对象/数组子表单、敏感确认+脱敏、未识别配置）；`src/views/EdgeEnv.vue` 支持 `expert` prop（普通页 `常用配置` 与日志轮转补全/高级插件提示；专家页标题/`专家模式`徽标/`全部参数`）；`src/views/EdgeEnvAdvanced.vue` 独立路由入口
  - `src/router/index.ts` 注册 `edge_env_expert_mode` 路由、`src/components/AppSidebar.vue` 独立菜单项、`src/stores/features.ts` 显式 opt-in（缺省/false 均关闭）、`src/router/navMeta.ts` 登记面包屑/搜索映射
- 测试：`edgeEnvSchema.test.ts`、`edgeEnvStructure.test.ts`、`EdgeEnv.test.ts`、`router/index.test.ts`、`AppSidebar.test.ts` 及 12 个相关/守卫文件合计 394 passed；`vue-tsc -b` 0 error；eslint 改动文件 0 error（仅既有 any warning）。
- 真机（localhost:12345）：开关 false 时菜单无「edge.env 高级配置」、`/edge-env/advanced` 不可达、普通页无专家文案；切 `edge_env_expert_mode: true`（热加载）后菜单出现并指向 `/edge-env/advanced`，专家页标题/徽标/「全部参数」页签与面包屑「边缘网络 / edge.env 高级配置」正常，10 分组 96 字段渲染；搜索 `resolver` 过滤 1 分组 2 字段；敏感项修改弹确认，取消恢复原值；高级插件写法/未识别配置卡片正常；1600/1366/1280 无横向溢出；控制台 0 error。验证后已还原 `edge_env_expert_mode: false`。
- `openspec validate --all`：243 passed / 0 failed（仅既有 Purpose 过短 warning）。

## 5. 评审反馈修复（2026-12-21）

- [x] 5.1 专家页中间全部参数区域补齐 padding（`.ee-expert` 14px 水平内距 + 10px 底距、内部滚动 max-height 640px，对齐设计 `.ab-form`）
- [x] 5.2 专家页顶部新增「模块开关」：7 个模块（HTTP / Stream / HTTP-edge / HTTP-admin / HTTP-static / Stream-edge / Stream-admin），`NO` 前缀重命名开关；父模块禁用时子模块开关禁用；禁用模块的字段显示阻止提示并禁止编辑
- [x] 5.3 `edgeEnvStructure.ts` 模块态/切换函数（保留块内容与注释、开启缺失块补建、tolerant 解析允许禁用模块）；前后端 `validateEdgeEnvConfig` / `validate_edge_env` 识别 `NOhttp`/`NOedge`/`NOadmin`
- [x] 5.4 测试：`edgeEnvStructure.test.ts` 新增模块开关与 tolerant 解析（36 passed）、`edgeEnvValidate.test.ts` 新增模块禁用校验（15 passed）、`EdgeEnv.test.ts` 新增专家页模块开关/字段阻止（76 passed）、后端 `test_yaml_validator.py` 新增 NO 模块校验（63 passed 含 cluster_edge_env）
- [x] 5.5 真机：补测 `.ee-expert` computed padding=14px/10px、7 个模块开关、关闭 stream 字段阻止与恢复、关闭 http 子开关联动禁用、检查器/无溢出/控制台 0 error；同步设计页 `docs/ui/tmp/edge-env-expert-mode.html` 模块开关区块

## 6. 评审反馈修复（2026-12-21 第二轮）

- [x] 6.1 专家页字段行改为单行紧凑布局（对齐普通页参数配置区）：移除字段描述独立行（改为 label `title`）、移除重复「未配置 · 默认 …」行（由 input placeholder 承担）、路径单行省略加 `title`、模块开关行单行展示、分组描述单行省略带 `title`
- [x] 6.2 密码字段默认值：`edge.admin_encrypt_salt` / `edge.admin_decrypt_salt` schema 默认值改为 Edge 默认 SM4 密钥 `a16bc20453da220f`，未配置时输入框以掩码展示默认值、点击「显示」可见；`edge.admin_key` key 行新增显示/隐藏按钮
- [x] 6.3 测试：`EdgeEnv.test.ts` 新增未配置密码默认值显示/显示切换/admin_key 显示切换用例、更新默认值占位断言；EdgeEnv/edgeEnvStructure/edgeEnvValidate/edgeEnvSchema 133 passed；`vue-tsc -b` 0 error
- [x] 6.4 真机：专家页 96 字段单行高度 34–35px（多行字段仅 wide 控件）、7 模块行 26px、未配置 salt 显示默认 `a16bc20453da220f` 且显示切换正常、admin_key 显示切换正常、三视口无横向溢出、控制台 0 error

## 7. 默认开启调整（2026-12-21）

- [x] 7.1 `backend/features.yaml` 与 `product/linux/panshi/backend/features.yaml` 默认 `edge_env_expert_mode: true`；前端 features store 移除显式 opt-in 特判，未列出/缺省按 opt-out 默认开启，仅显式 false 关闭；更新 features-config 文档与 openspec 规格/提案/设计
- [x] 7.2 测试更新：AppSidebar 未列出 feature 时显示高级配置、显式 false 隐藏；router/AppSidebar/EdgeEnv 相关回归

## 8. 监听行内换行修复（2026-12-21）

- [x] 8.1 修复 `.expert-field .ee-input { width:100% }` 误作用于监听行内输入（导致序号+地址+协议+SSL 竖排换行）：宽覆盖限定为 `.expert-field-control > .ee-input/.expert-select` 与 `.expert-secret > .ee-input`；`.ee-listen-row` 改 `flex-wrap: nowrap`，协议徽标/开关 `flex-shrink: 0`
- [x] 8.2 真机复测：3 条 HTTP 监听行高均 32px，序号/输入/HTTPS 徽标/SSL 开关/删除按钮同一水平行；1600/1366/1280 无横向溢出、控制台 0 error；EdgeEnv 单测 77 passed、vue-tsc 0 error

## 9. 专家页插件开关增删改名（2026-12-21）

- [x] 9.1 共享 `validatePluginName` 抽到 `edgeEnvStructure.ts`（普通页/专家页同源校验）；专家页插件行支持序号、可改名校验、布尔/数字优先级/对象形态展示与删除按钮，新增走行内待确认行（Enter/失焦确认、Esc 取消、行内错误）
- [x] 9.2 对象高级写法行在专家页窄栏内换行展示完整 meta（pill 截断 + title、`对象形态请在 YAML 原文编辑`），删除按钮不被裁切
- [x] 9.3 测试：`EdgeEnv.test.ts` 新增专家页插件改名/重名拒绝/删除优先级/新增/非法校验与 Esc 用例（80 passed）；vue-tsc 0 error
- [x] 9.4 真机：专家页插件改名、删除数字优先级、新增、对象行布局、三个视口无横向溢出、控制台 0 error

## 10. 专家页配置摘要切换为高级配置项目（2026-12-21）

- [x] 10.1 专家页右侧摘要由普通页摘要改为：模块开关（启用/总数 + 禁用/未配置）+ 10 个 `EDGE_ENV_GROUPS` 分组项（标题、字段总数、code、已配置项数）；普通页摘要保持原样
- [x] 10.2 `EdgeEnvExpertForm.locateGroup` 定义暴露：清空搜索、展开目标组、临时高亮 + 平滑滚动；模块开关项滚动定位到模块卡
- [x] 10.3 测试：`EdgeEnv.test.ts` 新增专家页摘要 11 项/定位展开高亮/无普通页摘要项断言（81 passed）；vue-tsc 0 error
- [x] 10.4 真机：专家页摘要展示模块开关 + 10 组、点击 DNS 组展开并高亮、三个视口无横向溢出、控制台 0 error

## 11. 编辑区高度自适应修复（2026-12-22）

- [x] 11.1 根因：`.ee-expert` 与普通页 `.ee-form` 写死 `max-height: 640px`，在中间栏高度 953px 时仅用 640px，导致展开底部「顶层 edge」分组内容 860px 出现内部滚动条且底部留空；直接去掉 max-height 又会让内容撑大网格行/整页
- [x] 11.2 修复：桌面端中间栏 `.ee-center { contain: size }`（`@media (min-width:1121px)`）使其不参与网格行高 intrinsic 计算，行高由节点栏/检查器决定；`.ee-expert` / `.ee-form` 移除固定 `max-height`，`flex:1; min-height:0; overflow-y:auto` 填充可用高度
- [x] 11.3 真机复测：收起全部→展开顶层 edge，`.ee-expert` 高度 953px、`scrollHeight == clientHeight == 953`、无滚动条；展开全部时高度保持 953px、内部滚动不撑高页面；普通页表单填满 775px 可用高度；1600/1366/1280 无横向溢出、0 console error

## 12. 专家组字段表格卡片化美化（方案 B，2026-12-22）

- [x] 12.1 每个分组字段包裹 `.expert-fields-card`（实线外框+圆角+surface 背景+overflow hidden）；字段行 padding 6px 10px、行间改 1px solid 实线、去浅虚线，加 hover/focus-within 淡 accent 背景
- [x] 12.2 分组头改浅灰底栏（98.5%）+ 1px 实线边框 + 圆角，标题 13px/600，折叠态去下间距；组内说明/风险提示与卡片间距对齐；列表型子表单圆角收敛 radius-sm
- [x] 12.3 字段网格列宽改为 `190px minmax(150px,1fr) minmax(140px,220px)`，wide 两列 `190px minmax(0,1fr)`
- [x] 12.4 真机复测：10 个字段卡片/96 字段正常渲染，computed 行分隔 `1px solid`、分组头浅灰底栏圆角正常，1600/1366/1280 无横向溢出、控制台 0 error；EdgeEnv 81 passed、vue-tsc 0 error
