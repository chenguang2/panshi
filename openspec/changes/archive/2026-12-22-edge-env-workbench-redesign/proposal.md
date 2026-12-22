# Proposal: edge-env-workbench-redesign

## Why

用户已定稿 `edge.env 配置` 页的 A+B 混合设计（设计页与可交互示例：`docs/ui/tmp/edge-env-redesign-ab-hybrid.html`）：
- 保留方案 B 的节点工作台骨架：左侧节点栏、右侧检查器、底部状态条；
- 以方案 A 的结构化配置表单为默认编辑面，YAML 原文作为高级页签兜底；
- 节点栏按用户裁决的**选项 1**：只显示在线/离线、Edge 路径与本会话读取时间，不请求节点级版本/同步状态，零后端改动。

当前 `frontend/src/views/EdgeEnv.vue` 仍是单节点 YAML 编辑 + 集群/节点下拉 + 弹窗链：加端口/开插件要手写缩进，多节点状态不可见，上限提示分散且无就地对齐出口。

## What Changes

- **页面重排为三栏工作台**（`EdgeEnv.vue`）：
  - 左栏 232px：集群 `ClusterSelect`（保持受控 `:model-value` + `@change` 契约）与节点卡片列表；每节点显示 `ip:management_port`、在线/离线徽标、Edge 路径、本会话读取时间（成功读取后记录，按 `HH:mm:ss` 展示）；切换节点/集群沿用既有 dirty 确认与 URL 同步；离线节点读取提示且不发 SSE。
  - 中间：`结构化配置 | YAML 原文` 页签；默认 `结构化配置`，YAML 原文页签继续使用 `MonacoEditor`（`language="yaml"`）。空内容仍显示独立 `.ee-empty-card` 引导（含「读取节点配置」）。
  - 右栏 284px 检查器：发布前检查（YAML 可解析、必填字段完整、监听端口合法、上传上限）、配置摘要（点击定位到对应区块）、变更（`+N −M` + 查看 diff 弹窗）、文件信息（路径/来源节点/读取时间）。
  - 底部状态条：内容来源/读取时间、`● 未发布修改`、上限胶囊（`data-test="edge-limit-chip"`）保持既有语义。
- **新增 `frontend/src/utils/edgeEnvStructure.ts`**：
  - `parseEdgeEnvStructure(content)` 解析结构化视图（基于 `yaml` parse；解析失败/缺必需结构返回 null，结构化页签显示回落提示并可切到 YAML 原文）；
  - 文本级编辑函数（保持注释、顺序与未知字段）：编辑/新增/删除 HTTP 对外与管理面监听、四层监听、`ssl`/`udp` 开关、管理面 `client_max_body_size`（含缺失时补写与按平台对齐）、`ex_plugins` / `ex_stream_plugins` 开关；无法定位时安全返回原内容。
- **上传上限提示去重/就地修复**：保留现有 `[data-test="edge-limit-hint"]` `ee-warn-bar` 警示；结构化页签在管理面上限字段旁同步显示状态并提供「按平台对齐」按钮（调用文本级写入平台值 `{platformMb}m`），仍遵守既有裁决（显式低于平台值时部署不自动抬升）。
- **既有流程不回退**：PageHeader 三按钮（读取节点配置=secondary、版本管理=secondary、发布=primary 唯一主色）、SSE 读取/发布、diff LCS 弹窗、节点选择、发布进度/重试、版本管理、dirty/离开/beforeunload 保护、`edgeEnvValidate` 校验、`fetchAllClusterNodes`、中继路径标注（`routeLabel`）全部保留。
- **测试更新与新增**：新增 `src/utils/__tests__/edgeEnvStructure.test.ts`；更新 `EdgeEnv.test.ts` 以匹配新布局并补充结构化编辑、节点栏会话读取时间、检查器、按平台对齐等用例；同步受影响源码守卫断言。
- **不在本变更**：后端接口/数据库/权限改动；节点级版本与同步状态徽标（选项 2）；本轮不实现节点配置矩阵/批量发布（方案 C）。

## Capabilities

### New Capabilities

- `edge-env-workbench`: edge.env 工作台三栏布局、左侧节点栏（选项 1 口径）、结构化配置与 YAML 原文双模、右侧检查器、上传上限就地对齐与既有行为保持。

### Modified Capabilities

（无：`edge-env-remote-editing` 的接口/发布/版本/保护要求保持不变，新增形态由 `edge-env-workbench` 承载。）

## Impact

- 前端：`frontend/src/views/EdgeEnv.vue`（布局与交互改造）、新增 `frontend/src/utils/edgeEnvStructure.ts`、样式在组件 scoped 内。
- 测试：新增 `edgeEnvStructure.test.ts`；更新 `EdgeEnv.test.ts`；视情况更新 `uxReviewM.source.test.ts` 等源码守卫断言（保持 `.ee-empty-card` 等合规约束）。
- 后端 / API / 数据库 / 依赖：无变更。
- 设计基线：实现后如需要可把 `docs/ui/Live-Artifact-5/proposal-c/edge-env.html` 同步为定稿样式（不影响本次接口契约）。
