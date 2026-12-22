# Tasks

## 1. TDD 红灯

- [x] 1.1 新增 `frontend/src/utils/__tests__/edgeEnvStructure.test.ts`：解析、监听增删/改址/SSL/UDP、管理面上限编辑/补齐、插件开关、注释与未知字段保留、非法 YAML 回落
- [x] 1.2 更新/新增 `frontend/src/views/__tests__/EdgeEnv.test.ts`：三栏布局与节点栏（在线/离线/路径/本会话读取时间/离线读取拦截）、结构化默认页签、YAML 原文页签保留、检查器检查/摘要/定位、按平台对齐、空白/回落态、既有发布/读取/保护行为回归

## 2. 实现

- [x] 2.1 新增 `frontend/src/utils/edgeEnvStructure.ts`（parse + 文本级编辑函数）
- [x] 2.2 改造 `frontend/src/views/EdgeEnv.vue`：三栏工作台布局、左侧节点栏（选项 1）、结构化/YAML 双模页签、右侧检查器、底部状态条；保留 PageHeader 动作与全部现有弹窗/流程
- [x] 2.3 节点本会话读取时间记录与集群切换清理；离线节点读取拦截
- [x] 2.4 上传上限就地对齐与警示/状态条/检查器联动

## 3. 验证

- [x] 3.1 新增与相关前端测试全绿（`edgeEnvStructure.test.ts`、`EdgeEnv.test.ts`、受影响源码守卫）
- [x] 3.2 `npx vue-tsc -b` 0 error；改动文件 eslint 检查
- [x] 3.3 真机验收（localhost:12345 admin/panshi123）：三栏渲染、节点栏、页签、结构化编辑、上限对齐、diff/发布弹窗；1600×1000 / 1366×768 无横向溢出
- [x] 3.4 `openspec validate --all`

## 4. 验证记录（2026-12-21）

- 前端单测：`src/utils/__tests__/edgeEnvStructure.test.ts` 15 passed；`src/views/__tests__/EdgeEnv.test.ts` 64 passed；相关源码守卫（uxReviewM / modalA11yCoverage / pageHeaderActions / clusterNodesFullFetch / relayRouteMetaSingleSource / toastOverlayZIndex）223 passed
- 类型与静态检查：`npx vue-tsc -b` 0 error；改动文件 eslint 0 error（仅既有 any warning）
- 真机（localhost:12345，admin/panshi123，cluster_id=1 上海局 / 192.168.63.213）：三栏工作台渲染、节点栏在线/路径/读取按钮、空态卡、检查器与文件信息正常；结构化页签解析出 HTTP 2 项/管理面 1 项/四层 1 项/插件 3 开启 / 5，`16m` 上限触发警示与「按平台对齐 32m」按钮，点击后警示消失、检查项转 ok、上限胶囊显示「上限 32MB / 平台 32MB」；YAML 原文页签 Monaco 懒加载正常渲染（`.monaco-editor` 可见）；1600×1000 / 1366×768 / 1280×800 页面 `scrollWidth == clientWidth` 无横向溢出；控制台 0 error
- `openspec validate --all`：242 passed / 0 failed（仅既有 Purpose 过短 warning）

- 视觉对齐修复（用户反馈初版与 A+B 设计页差距大）：定位为初版仅搭了骨架、未移植设计页 CSS/解剖（使用了全局 `.form-input`/`.btn` 与自造类），已按 `docs/ui/tmp/edge-env-redesign-ab-hybrid.html` 移植样式与模板（紧凑 26px 输入行、行号/协议徽章/开关/虚线添加钮、双列插件卡、检查器卡片、40px 页签、节点栏卡与底部信息）；真机截图复核结构页与空态，1366/1280/1600 无横向溢出，控制台 0 error；相关测试 302 passed、vue-tsc 0 error。

## 5. 补充：日志轮转与受信地址结构化设置（2026-12-21）

- [x] 5.1 扩展 `edgeEnvStructure.ts`：解析并文本级编辑 `plugin_attr.log_rotate`（全局字段/开关/按日志覆盖增删改名）与 `edge.trusted.addrs`（增删改，缺失块创建/空块清理）
- [x] 5.2 `EdgeEnv.vue` 结构化页签新增「日志轮转」「受信地址」两个分节、右侧配置摘要条目与快速定位、对应事件处理；样式沿用 `.ee-section` / `.ee-listen-row` 解剖
- [x] 5.3 新增/扩展单测：`edgeEnvStructure.test.ts` 26 passed（新增 11）；`EdgeEnv.test.ts` 新增 3 用例（合计 67 passed）
- [x] 5.4 真机复核与回归：`vue-tsc -b`、eslint、相关 vitest 全绿；Playwright 注入含该两段的配置验证渲染/编辑/无横向溢出

## 9. HTTP 自定义 include 结构化设置（2026-12-21）

- [x] 9.1 `EdgeEnvStructure` 新增 `httpCustomInclude` 解析 `deploy.http.custom.include`；普通页 HTTP 层新增子区（序号/路径输入/CONF 徽标/删除、添加按钮），右侧摘要新增「自定义 include」（条数 + 路径摘要）
- [x] 9.2 编辑复用文本级 `setStringListItem`/`addStringListItem`/`removeStringListItem`（保留注释、`custom` 下其他键与未知字段；缺失 `custom/include` 时添加自动创建嵌套块）
- [x] 9.3 测试：`edgeEnvStructure.test.ts` 新增解析与增删改 3 用例；`EdgeEnv.test.ts` 新增普通页 include 增改删与未配置添加入口 2 用例；117 passed

## 10. 插件开关增删改名（2026-12-21）

- [x] 10.1 `edgeEnvStructure.ts` 新增 `addPluginEntry`（分组缺失创建/默认 true/重复保护）、`renamePluginEntry`（保留值形态/对象子块/行内注释）、`removePluginEntry`（末项移除分组块、保留外部注释）
- [x] 10.2 普通页插件开关行改为：序号 + 可编辑插件名 + 启用开关或高级写法只读提示 + 删除按钮；每组下方添加行内待确认新行（Enter/失焦有效确认、Esc 取消、空名/非法字符/重名行内错误），高级写法行支持改名/删除并在窄卡片内换行展示 meta
- [x] 10.3 测试：`edgeEnvStructure.test.ts` 插件增删改名 3 用例；`EdgeEnv.test.ts` 插件改名/删除/新增/校验/取消 1 用例；EdgeEnv + edgeEnvStructure 121 passed、vue-tsc 0 error
- [x] 10.4 真机：改名 plugin_demo→plugin_demo-test1 保留注释；新增 new_plugin 追加为 true；非法名显示错误并留在待确认行；删光 ex_stream_plugins 后分组消失；按钮文案「添加七层插件/添加四层插件」；无横向溢出、控制台 0 error

## 11. 读取入口统一至选中节点卡（2026-12-22）

- [x] 11.1 删除 PageHeader「读取节点配置」按钮与左侧栏底部 `ee-rail-read` 按钮；节点卡改为 `.ee-node-card` 容器 + 同级 `.ee-node-select`（选择）与 `.ee-node-read`（仅选中节点显示，读取中禁用）
- [x] 11.2 空态引导文案改为「在左侧选中节点后点击「读取配置」载入当前配置」；读取仍复用 `startReadTemplate` 的离线拦截、编辑内容丢弃确认与进度弹窗
- [x] 11.3 测试更新：`EdgeEnv.test.ts` 页头无读取按钮/唯一主色发布、选中节点卡才显示 ee-node-read、点选 `.ee-node-select`、离线节点点击 `.ee-node-read` 拦截（81 passed）；`vue-tsc -b` 0 error
- [x] 11.4 真机：页头按钮仅「版本管理 / 发布」、rail-read=0、仅选中卡有「读取配置」按钮（190×26），1600/1366/1280 无横向溢出、控制台 0 error
